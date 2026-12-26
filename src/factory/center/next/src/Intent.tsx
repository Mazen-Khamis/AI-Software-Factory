// From an intent to an approved task (F2; ADR-0018 point 2, ADR-0022): the intent, the questions of the drafter and the
// answers, the draft, its rejection with a reason or its approval, then the approval of the states. The state of a draft
// is what the core answered last in this page: the contract has no resource that reads a draft branch yet.
import {useState,type ReactNode} from 'react'
import type {Envelope} from '../generated/envelope'
import {Act} from './Act'
import {answered} from './data'
import {link} from './route'
import type {Session} from '../generated/session'
import {SessionFacts,useSession} from './Session'
import {Facts,Resource,Value,ready,short} from './shared'

// The data of `factory intent --json` (schemas/cli/intent.schema.json), as the action answers it.
type Draft = {task:string, branch:string, head:string, base:string, requirement:string|null, plan:string|null, phase_run:string,
  rejections:number, intent_files:string[], draft_files:string[], waits_for:string, redraft_changes:string[], is_plan:boolean}
const TASK = /^TASK-\d{4}$/

export function Intent({project,query,revision,task:named}:{project:string, query:string, revision:number, task?:string}) {
  const [task,name] = useState(named ?? '')
  const [draft,hold] = useState<Draft>()
  const session = useSession(project,query,revision)
  const valid = TASK.test(task)
  const ids = {project, task}
  const keep = (answer:Envelope) => { if (answered(answer) && 'branch' in answer.data) hold(answer.data as Draft) }
  return <>
    <section><h2>Intent for a task of {project}</h2><article>
      <label>Task identifier, for example TASK-0004 <input value={task} onChange={event => name(event.target.value.trim())} pattern="TASK-\d{4}"
        aria-invalid={task !== '' && !valid}/></label>
      {task !== '' && !valid && <p role="alert">A task identifier is TASK- and four digits.</p>}
      {valid && <div className="controls">
        <Act op="submitIntent" ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>], ['Branch', <Value of={'draft/' + task}/>]]} onAnswer={keep}/>
        <Act op="answerQuestions" ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]} onAnswer={keep}/>
        <Act op="continueDraft" ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]} onAnswer={keep}/>
      </div>}
      <p className="dim">An intent of at most 4,000 characters is written on the branch draft/{valid ? task : 'TASK-…'} with the recording key and
        starts the drafting job; the job is followed here until it ends. The answers to its questions go the same way. If a job ended without a
        result, continue the draft.</p>
    </article></section>
    <section><h2>Draft of {valid ? task : 'the task'}</h2>
      {draft ? <DraftView draft={draft} project={project} session={ready(session)} onAnswer={keep}/> :
        <p className="dim">No answer of the drafter in this page yet. Submit the intent: the drafter's answer appears here, and the draft with its
          questions and content in <a href={link({screen:'drafts', project, task:valid ? task : undefined})}>Drafts</a>.</p>}
    </section>
    <section><h2>Session that signs the approvals</h2>
      <Resource of={session} title="Session">{data => <SessionFacts project={project} session={data}/>}</Resource>
    </section>
    <section><h2>States of the task</h2><article>
      <p className="dim">Once the draft is approved, the task is on the default branch; approving its states lets a run start.</p>
      {valid && <div className="controls"><Act op="approveStates" ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]} session={ready(session)}/>
        <Act op="startRun" ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]}/></div>}
      <p><a href={link({screen:'plans', project})}>Approve a plan with its budget in Plans →</a></p>
    </article></section>
  </>
}

function DraftView({draft,project,session,onAnswer}:{draft:Draft, project:string, session?:Session, onAnswer:(answer:Envelope) => void}) {
  const ids = {project, task:draft.task, head:draft.head}
  const folder = draft.intent_files[0]?.replace(/\/[^/]*$/,'') || '.factory/drafts/' + draft.task
  const facts:[string,ReactNode][] = [['Task', <Value of={draft.task}/>], ['Branch', <Value of={draft.branch}/>], ['Head commit', <Value of={draft.head} format={short}/>],
    ['Base', <Value of={draft.base} format={short}/>], ['Requirement', <Value of={draft.requirement}/>], ['Plan', <Value of={draft.plan}/>],
    ['Phase', <Value of={draft.phase_run}/>], ['Waits for', <Value of={draft.waits_for}/>], ['Rejections', <Value of={draft.rejections}/>],
    ['Files of the draft', <Value of={draft.draft_files.join(', ') || null}/>], ['Changed by the redraft', <Value of={draft.redraft_changes.join(', ') || null}/>]]
  return <article>
    <Facts rows={facts}/>
    {draft.waits_for === 'answers' && <p>The drafter asks its questions in <code>{folder}/questions.md</code> on <code>{draft.branch}</code>: the text of
      the questions is not delivered by a resource of the contract (not available here). Read it in the project, then answer above.</p>}
    {draft.waits_for === 'approval' && <p>The draft waits for your approval: read its files on <code>{draft.branch}</code>, then reject it with a reason or approve it.</p>}
    <div className="controls">
      <Act op="rejectDraft" ids={ids} facts={facts} onAnswer={onAnswer}/>
      {draft.is_plan ? <a href={link({screen:'drafts', project, task:draft.task})}>This draft is a plan: read its goal, tasks and budget and approve it in Drafts →</a> :
        <Act op="approveDraft" ids={ids} facts={facts} session={session} onAnswer={onAnswer}/>}
    </div>
  </article>
}
