// From an intent to an approved task (F2; ADR-0018 point 2, ADR-0022): the intent, the questions of the drafter and the
// answers, the draft, its rejection with a reason or its approval, then the approval of the states. The state of a draft
// is read from its branch (resource `draft`), never kept from an answer of this page (FR-164, issue #148).
import {useState,type ReactNode} from 'react'
import {Act,ActOnStates} from './Act'
import {readOnly,useResource,type Loaded} from './data'
import {Approved} from './Draft'
import {STATES,draftPath,stateWord,type Draft} from './drafts'
import {link} from './route'
import {JobNow} from './Run'
import type {Session} from '../generated/session'
import {SessionFacts,useSession} from './Session'
import {Facts,Resource,Value,ready,short} from './shared'

const TASK = /^TASK-\d{4}$/

export function Intent({project,query,revision,task:named}:{project:string, query:string, revision:number, task?:string}) {
  const [task,name] = useState(named ?? '')
  const session = useSession(project,query,revision)
  const valid = TASK.test(task)
  const ids = {project, task}
  const draft = useResource('draft', valid ? draftPath(project,task) + query : undefined, revision)
  const job = ready(draft)?.job
  return <>
    <section><h2>Intent for a task of {project}</h2><article>
      <label>Task identifier, for example TASK-0004 <input value={task} onChange={event => name(event.target.value.trim())} pattern="TASK-\d{4}"
        aria-invalid={task !== '' && !valid}/></label>
      {task !== '' && !valid && <p role="alert">A task identifier is TASK- and four digits.</p>}
      {valid && <div className="controls">
        <Act op="submitIntent" job={job} ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>], ['Branch', <Value of={'draft/' + task}/>]]}/>
        <Act op="answerQuestions" job={job} ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]}/>
        <Act op="continueDraft" job={job} ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]}/>
      </div>}
      <p className="dim">An intent of at most 4,000 characters is written on the branch draft/{valid ? task : 'TASK-…'} with the recording key and
        starts the drafting job; the job is followed here until it ends. The answers to its questions go the same way. If a job ended without a
        result, continue the draft.</p>
    </article></section>
    <section><h2>Draft of {valid ? task : 'the task'}</h2>
      {valid ? <DraftNow loaded={draft} project={project} task={task} session={ready(session)}/> :
        <p className="dim">{readOnly ? 'The drafts are on their own screen' : 'Name a task to see where its draft is; every draft is listed'} in <a href={link({screen:'drafts', project})}>Drafts</a>.</p>}
    </section>
    <section><h2>Session that signs the approvals</h2>
      <Resource of={session} title="Session">{data => <SessionFacts project={project} session={data}/>}</Resource>
    </section>
    <section><h2>States of the task</h2><article>
      <p className="dim">Once the draft is approved, the task is on the default branch; approving its states lets a run start.</p>
      {valid && <div className="controls"><ActOnStates op="approveStates" read={session} ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]} session={ready(session)}/>
        <Act op="startRun" job={job} ids={ids} facts={[['Project', <Value of={project}/>], ['Task', <Value of={task}/>]]}/></div>}
      <p><a href={link({screen:'plans', project})}>Approve a plan with its budget in Plans →</a></p>
    </article></section>
  </>
}

// Where the draft is, read from its branch or the default branch: the same after a reload and for a draft of the terminal.
function DraftNow({loaded,project,task,session}:{loaded:Loaded<Draft>, project:string, task:string, session?:Session}) {
  if (loaded.state === 'error') return <p className="dim">No draft shown: {loaded.text}. Submit the intent: the draft appears here and, with its
    questions and content, in <a href={link({screen:'drafts', project})}>Drafts</a>.</p>
  return <Resource of={loaded} title={'Draft of ' + task}>{draft => <DraftView draft={draft} project={project} session={session}/>}</Resource>
}

function DraftView({draft,project,session}:{draft:Draft, project:string, session?:Session}) {
  const ids = {project, task:draft.task, head:draft.head}
  const facts:[string,ReactNode][] = [['Task', <Value of={draft.task}/>], ['State', <strong className={STATES[draft.state]?.tone}>{stateWord(draft)}</strong>],
    ['Waits for', <Value of={draft.waits_for}/>], ['Branch', <Value of={draft.branch}/>], ['Head commit', <Value of={draft.head} format={short}/>],
    ['Requirement', <Value of={draft.requirement}/>], ['Plan', <Value of={draft.plan?.plan ?? null}/>], ['Rejections', <Value of={draft.rejections}/>]]
  const page = link({screen:'drafts', project, task:draft.task})
  return <article>
    <Facts rows={facts}/>
    <JobNow of={draft.job} refusal={draft.refusal}/>
    {draft.state === 'ready' ? <div className="controls">
      <Act op="rejectDraft" ids={ids} facts={facts}/>
      {draft.plan ? <a href={page}>This draft is a plan: read its goal, tasks and budget and approve it in Drafts →</a> :
        <Act op="approveDraft" ids={ids} facts={facts} session={session}/>}
    </div> : draft.state === 'approved' && <p><Approved draft={draft} project={project}/></p>}
    <p><a href={page}>Questions, answers and content of the draft →</a></p>
  </article>
}
