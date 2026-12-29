// The drafts of a project (F2; FR-190, ADR-0018 point 2, ADR-0022): the list with the state of each; one draft with the
// intent, the drafter's questions and their answers, the content read from the draft branch, then its rejection or approval.
// Read from the server only; the answers go through answerQuestions, a job followed in the dialog (FR-174).
import {useState,type ReactNode} from 'react'
import {Act} from './Act'
import {readOnly,useResource} from './data'
import {CONTENT,STATES,answersText,draftPath,draftsPath,filesOf,stateWord,type Draft} from './drafts'
import {link} from './route'
import {JobNow} from './Run'
import {ApprovePlanDraft,PlanDraft} from './PlanDraft'
import {useSession} from './Session'
import {Facts,Resource,Said,Value,ready,short,when} from './shared'

type Where = {project:string, query:string, revision:number}

export function DraftList({project,query,revision}:Where) {
  const loaded = useResource('drafts', draftsPath(project) + query, revision)
  return <section><h2>Drafts of {project}</h2>
    <Resource of={loaded} title={'Drafts of ' + project}>{data => <>{data.drafts.length ? <table>
      <thead><tr><th scope="col">Task</th><th scope="col">State</th><th scope="col">Branch</th><th scope="col">Created</th></tr></thead>
      <tbody>{data.drafts.map(draft => <tr key={draft.task}>
        <td><a href={link({screen:'drafts', project, task:draft.task, query})}><Value of={draft.task}/></a></td>
        <td><strong className={STATES[draft.state]?.tone}>{stateWord(draft)}</strong>{draft.merged && <><br/><Approved draft={draft} project={project}/></>}</td>
        <td><Value of={draft.branch}/></td><td><Value of={draft.created} format={when}/></td>
      </tr>)}</tbody></table> :
      <p className="dim">No draft in {project}. A draft appears here once an intent is submitted for a task
        {!readOnly && <>: <a href={link({screen:'intent', project})}>write an intent →</a></>}.</p>}
      {data.unreadable.map(entry => <p key={entry.branch} className="attention">▲ Branch <Value of={entry.branch}/> cannot be read: <Said text={entry.text}/></p>)}
    </>}</Resource>
  </section>
}

export function DraftPage({project,task,query,revision}:Where & {task:string}) {
  const loaded = useResource('draft', draftPath(project,task) + query, revision)
  return <Resource of={loaded} title={'Draft ' + task}>{draft => {
    const facts:[string,ReactNode][] = [['Project', <Value of={project}/>], ['Task', <Value of={draft.task}/>], ['Branch', <Value of={draft.branch}/>],
      ['State', <strong className={STATES[draft.state]?.tone}>{stateWord(draft)}</strong>], ['Merge commit', <Value of={draft.merged?.commit ?? null} format={short}/>], ['Created', <Value of={draft.created} format={when}/>],
      ['Head commit', <Value of={draft.head} format={short}/>], ['Requirement', <Value of={draft.requirement}/>], ['Rejections', <Value of={draft.rejections}/>]]
    return <>
      <section><h2>Draft {draft.task} of {project}</h2><article><Facts rows={facts}/>
        <p><a href={link({screen:'drafts', project, query})}>All drafts of {project} →</a></p></article></section>
      <section><h2>Intent</h2><article><pre>{draft.intent}</pre></article></section>
      <section><h2>Questions of the drafter</h2><Questions draft={draft} project={project} facts={facts}/></section>
      <section><h2>Content of the draft</h2><article>
        {!draft.content && <p className="dim">The branch holds no draft yet.</p>}
        {CONTENT.map(([part,name]) => <div key={part}><h3>{name}</h3>
          {filesOf(draft.content,part).length ? filesOf(draft.content,part).map(file => <div key={file.path}>
            <p><Value of={file.path}/></p><pre>{file.text}</pre></div>) : <p className="dim">none</p>}</div>)}</article></section>
      <section><h2>Decision on the draft</h2><JobNow of={draft.job} refusal={draft.refusal}/><Decision draft={draft} where={{project,query,revision}} facts={facts}/></section>
    </>
  }}</Resource>
}

// Each question with its answer, or a field for it; the answers are sent together once every open question has one.
function Questions({draft,project,facts}:{draft:Draft, project:string, facts:[string,ReactNode][]}) {
  const [typed,edit] = useState<Record<number,string>>({})
  if (!draft.questions.length) return <p className="dim">{draft.phase_due === 'questions' ? 'The drafter has not asked its questions yet.' : 'The drafter asked no question.'}</p>
  const text = answersText(draft.questions,typed)
  const open = draft.questions.some(question => question.answer === null)
  return <article><ol>{draft.questions.map(question => <li key={question.number} value={question.number}>
      <p>{question.text}</p>
      {question.assumption !== null && <p className="dim">Assumption if not answered: {question.assumption}</p>}
      {question.answer !== null ? <><p className="dim">Answer</p><pre>{question.answer}</pre></> : readOnly ? <p className="dim">Not answered yet.</p> :
        <label>Answer to question {question.number}<textarea rows={3} value={typed[question.number] ?? ''}
          onChange={event => edit({...typed, [question.number]:event.target.value})}/></label>}
    </li>)}</ol>
    {draft.answers !== null && <details><summary>The answers file as given</summary><pre>{draft.answers}</pre></details>}
    {open && !readOnly && <div className="controls">{text ? <Act op="answerQuestions" ids={{project, task:draft.task}} facts={facts} text={text} job={draft.job}/> :
      <p className="dim">Answer every open question to send the answers.</p>}</div>}
  </article>
}

// Where an approved draft went: its plan, or its task in the project.
export function Approved({draft,project}:{draft:Pick<Draft,'task'|'merged'>, project:string}) {
  return draft.merged?.plan ? <a href={link({screen:'plans', project})}>Plan {draft.merged.plan} →</a> :
    <a href={link({screen:'project', project, task:draft.task})}>Task {draft.task} →</a>
}

// What happens next with a draft that waits for no decision.
function nextText(draft:Draft) {
  if (draft.state === 'approved') return 'Approved: the ' + (draft.plan ? 'plan' : 'task') + ' is on the default branch.' +
    (readOnly ? '' : draft.plan ? ' Start it in Plans.' : ' Approve its states in the project.')
  if (draft.state === 'questions') return 'The drafter waits for the answers to its questions; the draft follows them.'
  if (draft.state === 'drafting') return draft.phase_due === 'questions' ? 'The drafter reads the intent; its questions appear here.' :
    'The answers are given; the drafter writes the draft, which appears here.'
  if (draft.state === 'rejected') return draft.waits_for === 'drafter' ? 'Rejected: the drafter drafts again; the new draft appears here.' :
    'Rejected for the last time: no further draft follows; the task or a new intent is written by the owner.'
  return 'No decision is open.'
}

// Reject with a reason or approve, while the draft waits for the review; otherwise what happens next.
function Decision({draft,where,facts}:{draft:Draft, where:Where, facts:[string,ReactNode][]}) {
  const session = useSession(where.project,where.query,where.revision)
  const ids = {project:where.project, task:draft.task, head:draft.head}
  if (draft.state === 'ready') return <article>
    <p>{readOnly ? 'The draft waits for the decision of the owner.' : 'Read the content above, then reject the draft with a reason or approve it.'}</p>
    {draft.plan && <PlanDraft plan={draft.plan}/>}
    <div className="controls"><Act op="rejectDraft" ids={ids} facts={facts}/>
      {draft.plan ? <ApprovePlanDraft {...ids} job={draft.job} plan={draft.plan} facts={facts} session={ready(session)}/> :
        <Act op="approveDraft" ids={ids} facts={facts} session={ready(session)}/>}</div></article>
  return <article><p className="dim">{nextText(draft)}</p>
    {draft.phase_due && !readOnly && <><p className="dim">If its job is over and nothing came of it, continue the draft: a result that waits is
      written; only if there is none, a new job starts.</p>
      <div className="controls"><Act op="continueDraft" ids={ids} facts={facts} job={draft.job}/></div></>}
    {draft.state === 'approved' && <p><Approved draft={draft} project={where.project}/></p>}
  </article>
}
