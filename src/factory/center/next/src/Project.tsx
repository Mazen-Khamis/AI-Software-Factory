// One project: its status, its requirements and tasks, its latest runs with their verification, its sums and its session.
// A task can have its states approved or a run started; the change of a run can be approved, rejected or merged, a run
// resumed or verified (FR-174, IR-035).
import type {ReactNode} from 'react'
import type {Inbox} from '../generated/inbox'
import type {Project as ProjectData} from '../generated/project'
import {Act} from './Act'
import {ChangeActions,type RunRow} from './Change'
import {readOnly,useResource,type Loaded} from './data'
import {link} from './route'
import type {Session} from '../generated/session'
import {SessionFacts,useSession} from './Session'
import {Command,Facts,Light,Resource,Value,ready,short} from './shared'

const NOT_DELIVERED = 'not available: the core does not deliver this yet'

export function Project({id,query,revision,task,run}:{id:string, query:string, revision:number, task?:string, run?:string}) {
  const loaded = useResource('project', 'projects/' + encodeURIComponent(id) + query, revision)
  const session = useSession(id,query,revision)
  const inbox = useResource('inbox', 'inbox' + query, revision)
  return <>
    <section><h2>Project {id}</h2>
      <Resource of={loaded} title={'Project ' + id}>{data => <article>
        <Facts rows={[['Status', <Light of={data.light}/>], ['Why', <Value of={data.light?.text}/>],
          ['Repository', <Value of={data.project.repository}/>], ['Confidentiality', <Value of={data.project.confidentiality}/>],
          ...folderRow(data.project.folder), ['Agent', <Value of={data.frame?.agent}/>]]}/>
        <p>{!readOnly && <><a href={link({screen:'intent', project:id})}>Write an intent for a new task →</a> · </>}<a href={link({screen:'plans', project:id})}>Plans →</a></p>
      </article>}</Resource>
    </section>
    <section><h2>Session</h2>
      <Resource of={session} title="Session">{data => <SessionFacts project={id} session={data}/>}</Resource>
    </section>
    <Resource of={loaded} title="Requirements and runs">{data => <>
      <section><h2>Requirements and tasks</h2><Tasks data={data} project={id} session={ready(session)} chosen={task}/></section>
      <section><h2>Latest runs and their verification</h2><Runs runs={data.runs} project={id} chosen={run} inbox={inbox} session={ready(session)}/></section>
      <section><h2>Summary</h2>{data.summary ? <article><Facts rows={[
        ['Changes verified', <Value of={data.summary.changes_verified}/>], ['Changes merged', <Value of={data.summary.changes_merged}/>],
        ['Approvals', <Value of={data.summary.approvals}/>], ['Rejections', <Value of={data.summary.rejections}/>],
        ['Blocker decisions', <Value of={data.summary.blocker_decisions}/>], ['Steps done by the factory', <Value of={data.summary.steps_by_factory}/>]
      ]}/></article> : <p className="dim">{NOT_DELIVERED}</p>}</section>
    </>}</Resource>
  </>
}

// The folder of a project is a path of this machine: never a row of the public view (FR-166).
function folderRow(folder:unknown):[string,ReactNode][] {
  return readOnly ? [] : [['Folder', <Value of={folder}/>]]
}

function Tasks({data,project,session,chosen}:{data:ProjectData, project:string, session?:Session, chosen?:string}) {
  if (!data.requirements) return <p className="dim">{NOT_DELIVERED}</p>
  if (!data.requirements.length) return <p className="dim">No requirement yet. Requirements and their tasks appear here once they are on the default branch.</p>
  return <table><thead><tr><th scope="col">Requirement</th><th scope="col">Statement</th><th scope="col">Task</th><th scope="col">Status</th>
    <th scope="col">Runs</th><th scope="col">Latest run</th>{!readOnly && <th scope="col">Act</th>}</tr></thead>
    <tbody>{data.requirements.flatMap(requirement => requirement.tasks.length ? requirement.tasks.map(task => {
      const facts:[string,ReactNode][] =[['Task', <Value of={task.id}/>], ['Requirement', <Value of={requirement.id}/>], ['Statement', requirement.statement]]
      return <tr key={task.id} aria-selected={task.id === chosen || undefined}>
        <td><code>{requirement.id}</code></td><td>{requirement.statement}</td><td><Value of={task.id}/></td>
        <td><strong className={task.status}>{task.status}</strong></td><td><Value of={task.runs}/></td><td><Value of={task.latest_run}/></td>
        {!readOnly && <td><div className="controls"><Act op="approveStates" ids={{project, task:task.id}} facts={facts} session={session}/>
          <Act op="startRun" ids={{project, task:task.id}} facts={facts}/></div></td>}
      </tr>
    }) : [<tr key={requirement.id}><td><code>{requirement.id}</code></td><td>{requirement.statement}</td><td colSpan={readOnly ? 4 : 5}><Value of={null}/></td></tr>])}
    </tbody></table>
}

function Runs({runs,project,chosen,inbox,session}:{runs:RunRow[], project:string, chosen?:string, inbox:Loaded<Inbox>, session?:Session}) {
  if (!runs) return <p className="dim">{NOT_DELIVERED}</p>
  if (!runs.length) return <p className="dim">No run yet. A run appears here when a task is started.</p>
  const columns = ['run','task','outcome','pr','state','head','evidence','approval','blocker','verify-trusted','approval-gate'] as const
  return <table><thead><tr>{columns.map(column => <th key={column} scope="col">{column}</th>)}{!readOnly && <th scope="col">Act</th>}</tr></thead>
    <tbody>{runs.map(entry => <tr key={entry.run} aria-selected={entry.run === chosen || undefined}>
      {columns.map(column => <td key={column}><Value of={entry[column]} format={column === 'head' ? short : undefined}/></td>)}
      {!readOnly && <td><details><summary>Act on the run</summary><div className="controls">
        <ChangeActions project={project} task={entry.task} run={entry.run} row={entry} inbox={inbox} session={session}/>
        {(['resumeRun','verifyRun'] as const).map(op => <Act key={op} op={op} ids={{project, task:entry.task, run:entry.run}}
          facts={[['Task', <Value of={entry.task}/>], ['Run', <Value of={entry.run}/>], ['Head commit', <Value of={entry.head}/>], ['Evidence', <Value of={entry.evidence}/>]]}/>)}
      </div></details></td>}
    </tr>)}</tbody></table>
}

export function Projects({query,revision}:{query:string, revision:number}) {
  const loaded = useResource('projects', 'projects' + query, revision)
  return <section><h2>Registered projects</h2>
    <Resource of={loaded} title="Projects">{data => data.projects.length ? <>
      {!readOnly && <p className="dim">Registry · <Value of={data.registry}/></p>}
      {data.projects.map((entry,index) => <article key={index}>
        <div className="row">{entry.project.id ? <a href={link({screen:'project', project:entry.project.id})}>{entry.project.id} ↗</a> : <Value of={null}/>}
          <strong className={entry.readable ? 'ok' : 'blocked'}>{entry.readable ? '● readable' : '■ not readable'}</strong></div>
        <p className="dim">Repository <Value of={entry.project.repository}/> · Confidentiality <Value of={entry.project.confidentiality}/>
          {!readOnly && <> · Folder <Value of={entry.project.folder}/></>}</p>
        {entry.error && !readOnly && <p role="alert">{entry.error}</p>}
      </article>)}
    </> : readOnly ? <p className="dim">This snapshot holds no project.</p> : <p className="dim">No project is registered. A project is registered in the terminal: <Command text="factory projects add FOLDER"/></p>}</Resource>
  </section>
}
