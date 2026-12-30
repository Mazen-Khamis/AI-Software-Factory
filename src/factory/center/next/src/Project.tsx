// One project: its status, its requirements and tasks, its latest runs with their verification, its sums and its session.
// A task can have its states approved or a run started; the change of a run can be approved, rejected or merged, a run
// resumed or verified (FR-174, IR-035).
import type {ReactNode} from 'react'
import type {Inbox as InboxData} from '../generated/inbox'
import type {Project as ProjectData} from '../generated/project'
import {Act,ActOnStates} from './Act'
import {ChangeActions} from './Change'
import {Card} from './Card'
import {readOnly,useResource,type Loaded} from './data'
import {Inbox} from './Inbox'
import {Figures} from './Overview'
import {Memory} from './Memory'
import {OperationsManager} from './OperationsManager'
import {link} from './route'
import {AgentJob,JobNow,Known,NextStep,OnGitHub,Ordered,State,type RunRow} from './Run'
import type {Session} from '../generated/session'
import {SessionFacts,useSession} from './Session'
import {Signatures} from './Signatures'
import {Badge,Command,Facts,LastStop,Light,Resource,Status,Value,ready,short} from './shared'

const NOT_DELIVERED = 'not available: the core does not deliver this yet'

export function Project({id,query,task,run}:{id:string, query:string, task?:string, run?:string}) {
  const loaded = useResource('project', 'projects/' + encodeURIComponent(id) + query)
  const session = useSession(id,query)
  const inbox = useResource('inbox', 'inbox' + query)
  const summary = ready(loaded)?.summary
  return <>
    <Figures of={[['Changes merged',summary?.changes_merged], ['Changes verified',summary?.changes_verified], ['Approvals',summary?.approvals],
      ['Rejections',summary?.rejections], ['Blocker decisions',summary?.blocker_decisions], ['Steps done by the factory',summary?.steps_by_factory]]}/>
    <div className="overview"><Inbox project={id} query={query} overview/><div><OperationsManager project={id} query={query}/><Signatures projects={[id]} query={query}/></div></div>
    <Card title={'Project ' + id}>
      <Resource of={loaded} title={'Project ' + id}>{data => <article>
        <Facts rows={[['Status', <Light of={data.light}/>], ['Why', <Value of={data.light?.text}/>],
          ['Repository', <Value of={data.project.repository}/>], ['Confidentiality', <Value of={data.project.confidentiality}/>],
          ...folderRow(data.project.folder), ['Agent', <Value of={data.frame?.agent}/>]]}/>
        <p>{!readOnly && <><a href={link({screen:'intent', project:id})}>Write an intent for a new task →</a> · </>}<a href={link({screen:'plans', project:id})}>Plans →</a></p>
      </article>}</Resource>
    </Card>
    <Card title="Session">
      <Resource of={session} title="Session">{data => <SessionFacts project={id} session={data}/>}</Resource>
    </Card>
    <Resource of={loaded} title="Requirements and runs">{data => <>
      <Card title="Requirements and tasks"><Tasks data={data} read={loaded} project={id} session={ready(session)} chosen={task}/></Card>
      <Card title="Latest runs and their verification"><Runs data={data} project={id} chosen={run} inbox={inbox} session={ready(session)}/></Card>
    </>}</Resource>
    <Memory project={id} query={query}/>
  </>
}

// The folder of a project is a path of this machine: never a row of the public view (FR-166).
function folderRow(folder:unknown):[string,ReactNode][] {
  return readOnly ? [] : [['Folder', <Value of={folder}/>]]
}

function Tasks({data,read,project,session,chosen}:{data:ProjectData, read:Loaded<unknown>, project:string, session?:Session, chosen?:string}) {
  if (!data.requirements) return <p className="dim">{NOT_DELIVERED}</p>
  if (!data.requirements.length) return <p className="dim">No requirement yet. Requirements and their tasks appear here once they are on the default branch.</p>
  return <table><thead><tr><th scope="col">Requirement</th><th scope="col">Statement</th><th scope="col">Task</th><th scope="col">Status</th>
    <th scope="col">Runs</th><th scope="col">Latest run</th>{!readOnly && <><th scope="col">Next</th><th scope="col">Act</th></>}</tr></thead>
    <tbody>{data.requirements.flatMap(requirement => requirement.tasks.length ? requirement.tasks.map(task => {
      const facts:[string,ReactNode][] =[['Task', <Value of={task.id}/>], ['Requirement', <Value of={requirement.id}/>], ['Statement', requirement.statement]]
      return <tr key={task.id} aria-selected={task.id === chosen || undefined}>
        <td><code>{requirement.id}</code></td><td>{requirement.statement}</td><td><Value of={task.id}/></td>
        <td><Status of={task.status}/></td><td><Value of={task.runs}/></td><td><Value of={task.latest_run}/></td>
        {!readOnly && <><td><NextStep of={task.next}/><JobNow of={task.job} refusal={task.refusal}/><LastStop of={task.last_stop}/></td>
        <td><div className="controls"><ActOnStates op="approveStates" read={read} ids={{project, task:task.id}} facts={facts} session={session}/>
          <Act op="startRun" ids={{project, task:task.id}} facts={facts} job={task.job}/></div></td></>}
      </tr>
    }) : [<tr key={requirement.id}><td><code>{requirement.id}</code></td><td>{requirement.statement}</td><td colSpan={readOnly ? 4 : 6}><Value of={null}/></td></tr>])}
    </tbody></table>
}

type RunsProps = {data:ProjectData, project:string, chosen?:string, inbox:Loaded<InboxData>, session?:Session}

function Runs({data,project,chosen,inbox,session}:RunsProps) {
  if (!data.runs) return <p className="dim">{NOT_DELIVERED}</p>
  if (!data.runs.length) return <p className="dim">No run yet. A run appears here when a task is started.</p>
  const tasks = data.requirements?.flatMap(requirement => requirement.tasks) ?? []
  const columns = ['Run','State',...(readOnly ? [] : ['Next','Agent job']),'Change','Evidence, approval, blocker',...(readOnly ? [] : ['Act'])]
  return <table><thead><tr>{columns.map(column => <th key={column} scope="col">{column}</th>)}</tr></thead>
    <tbody>{data.runs.map(run => <tr key={run.run} aria-selected={run.run === chosen || undefined}>
      <td><Value of={run.run}/><br/>Task <Value of={run.task}/><Ordered of={run}/></td>
      <td><State run={run}/></td>
      {!readOnly && <><td><NextStep of={run.next}/><JobNow of={run.job} refusal={run.refusal}/><LastStop of={tasks.find(task => task.latest_run === run.run)?.last_stop}/></td>
        <td><AgentJob of={run.agent_job}/></td></>}
      <td>Commit · <Known of={run.head} why={run.not_yet?.head} format={short}/><OnGitHub of={run.github}/></td>
      <td>Evidence · <Known of={run.evidence} why={run.not_yet?.evidence}/><br/>Approval · <Known of={run.approval} why={run.not_yet?.approval}/>
        <br/>Rejection · <Known of={run.rejection}/><br/>Blocker · <Known of={run.blocker}/></td>
      {!readOnly && <td><RunActions run={run} project={project} inbox={inbox} session={session}/></td>}
    </tr>)}</tbody></table>
}

function RunActions({run,project,inbox,session}:{run:RunRow, project:string, inbox:Loaded<InboxData>, session?:Session}) {
  const facts:[string,ReactNode][] = [['Task', <Value of={run.task}/>], ['Run', <Value of={run.run}/>], ['Head commit', <Value of={run.head}/>],
    ['Evidence', <Value of={run.evidence}/>]]
  return <details><summary>Act on the run</summary><div className="controls">
    <ChangeActions project={project} task={run.task} run={run.run} row={run} inbox={inbox} job={run.job} session={session}/>
    {(['resumeRun','verifyRun'] as const).map(op => <Act key={op} op={op} ids={{project, task:run.task, run:run.run}} facts={facts} job={run.job}/>)}
  </div></details>
}

export function Projects({query}:{query:string}) {
  const loaded = useResource('projects', 'projects' + query)
  return <Card title="Registered projects">
    <Resource of={loaded} title="Projects">{data => data.projects.length ? <>
      {!readOnly && <p className="dim">Registry · <Value of={data.registry}/></p>}
      {data.projects.map((entry,index) => <article key={index}>
        <div className="row">{entry.project.id ? <a href={link({screen:'project', project:entry.project.id})}>{entry.project.id} ↗</a> : <Value of={null}/>}
          <Badge tone={entry.readable ? 'ok' : 'blocked'}>{entry.readable ? '● readable' : '■ not readable'}</Badge></div>
        <p className="dim">Repository <Value of={entry.project.repository}/> · Confidentiality <Value of={entry.project.confidentiality}/>
          {!readOnly && <> · Folder <Value of={entry.project.folder}/></>}</p>
        {entry.error && !readOnly && <p role="alert">{entry.error}</p>}
      </article>)}
    </> : readOnly ? <p className="dim">This snapshot holds no project.</p> : <p className="dim">No project is registered. A project is registered in the terminal: <Command text="factory projects add FOLDER"/></p>}</Resource>
  </Card>
}
