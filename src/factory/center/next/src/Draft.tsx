// The drafts of a project (F2; FR-190, ADR-0018 point 2, ADR-0022): the list with the state of each; one draft with the
// intent, the drafter's questions and their answers, the content read from the draft branch, then its rejection or approval.
// Read from the server only; the answers go through answerQuestions, a job followed in the dialog (FR-174).
import {useState,type ReactNode} from 'react'
import {Act} from './Act'
import {readOnly,useResource} from './data'
import {CONTENT,STATES,answersText,draftPath,draftsPath,type Draft} from './drafts'
import {link} from './route'
import {useSession} from './Session'
import {Facts,Resource,Value,ready,when} from './shared'

type Where = {project:string, query:string, revision:number}

export function DraftList({project,query,revision}:Where) {
  const loaded = useResource('drafts', draftsPath(project) + query, revision)
  return <section><h2>Drafts of {project}</h2>
    <Resource of={loaded} title={'Drafts of ' + project}>{data => data.drafts.length ? <table>
      <thead><tr><th scope="col">Task</th><th scope="col">State</th><th scope="col">Branch</th><th scope="col">Created (UTC)</th></tr></thead>
      <tbody>{data.drafts.map(draft => <tr key={draft.task}>
        <td><a href={link({screen:'drafts', project, task:draft.task, query})}><Value of={draft.task}/></a></td>
        <td><strong className={STATES[draft.state]?.tone}>{STATES[draft.state]?.word ?? draft.state}</strong></td>
        <td><Value of={draft.branch}/></td><td><Value of={draft.created} format={when}/></td>
      </tr>)}</tbody></table> :
      <p className="dim">No draft in {project}. A draft appears here once an intent is submitted for a task
        {!readOnly && <>: <a href={link({screen:'intent', project})}>write an intent →</a></>}.</p>}</Resource>
  </section>
}

export function DraftPage({project,task,query,revision}:Where & {task:string}) {
  const loaded = useResource('draft', draftPath(project,task) + query, revision)
  return <Resource of={loaded} title={'Draft ' + task}>{draft => {
    const facts:[string,ReactNode][] = [['Project', <Value of={project}/>], ['Task', <Value of={draft.task}/>], ['Branch', <Value of={draft.branch}/>],
      ['State', <strong className={STATES[draft.state]?.tone}>{STATES[draft.state]?.word ?? draft.state}</strong>], ['Created (UTC)', <Value of={draft.created} format={when}/>]]
    return <>
      <section><h2>Draft {draft.task} of {project}</h2><article><Facts rows={facts}/>
        <p><a href={link({screen:'drafts', project, query})}>All drafts of {project} →</a></p></article></section>
      <section><h2>Intent</h2><article><pre>{draft.intent}</pre></article></section>
      <section><h2>Questions of the drafter</h2><Questions draft={draft} project={project} facts={facts}/></section>
      <section><h2>Content of the draft</h2><article>{CONTENT.map(([key,name]) => <div key={key}>
        <h3>{name}</h3>{draft.content[key] === null ? <p className="dim">none</p> : <pre>{draft.content[key]}</pre>}</div>)}</article></section>
      <section><h2>Decision on the draft</h2><Decision draft={draft} where={{project,query,revision}} facts={facts}/></section>
    </>
  }}</Resource>
}

// Each question with its answer, or a field for it; the answers are sent together once every open question has one.
function Questions({draft,project,facts}:{draft:Draft, project:string, facts:[string,ReactNode][]}) {
  const [typed,edit] = useState<Record<number,string>>({})
  if (!draft.questions.length) return <p className="dim">The drafter asked no question.</p>
  const text = answersText(draft.questions,typed)
  const open = draft.questions.some(question => question.answer === null)
  return <article><ol>{draft.questions.map((question,index) => <li key={index}>
      <p>{question.text}</p>
      {question.answer !== null ? <><p className="dim">Answer</p><pre>{question.answer}</pre></> : readOnly ? <p className="dim">Not answered yet.</p> :
        <label>Answer to question {index + 1}<textarea rows={3} value={typed[index] ?? ''} onChange={event => edit({...typed, [index]:event.target.value})}/></label>}
    </li>)}</ol>
    {open && !readOnly && <div className="controls">{text ? <Act op="answerQuestions" ids={{project, task:draft.task}} facts={facts} text={text}/> :
      <p className="dim">Answer every open question to send the answers.</p>}</div>}
  </article>
}

// Reject with a reason or approve, while the draft waits for the review; otherwise what happens next.
function Decision({draft,where,facts}:{draft:Draft, where:Where, facts:[string,ReactNode][]}) {
  const session = useSession(where.project,where.query,where.revision)
  const ids = {project:where.project, task:draft.task}
  if (draft.state === 'ready') return <article><p>Read the content above, then reject the draft with a reason or approve it.</p>
    <div className="controls"><Act op="rejectDraft" ids={ids} facts={facts}/><Act op="approveDraft" ids={ids} facts={facts} session={ready(session)}/></div></article>
  return <article><p className="dim">{{questions:'The drafter waits for the answers to its questions; the draft follows them.',
    approved:'Approved: the task is on the default branch. Approve its states in the project.',
    rejected:'Rejected: the drafter drafts again; the new draft appears here.'}[draft.state] ?? 'No decision is open.'}</p>
    {draft.state === 'approved' && <p><a href={link({screen:'project', project:where.project, task:draft.task})}>Project {where.project} →</a></p>}
  </article>
}
