// The inbox (F1, F4): what waits for the human, each item with its reason, its evidence and the control that acts on it;
// the command of the core stays beside it as text (IR-021). The session of the item's project decides whether a control
// of the owner's authority is live (FR-174, FR-192).
import type {ReactNode} from 'react'
import type {Inbox as InboxData} from '../generated/inbox'
import {Act,ActOnStates} from './Act'
import {ChangeActions} from './Change'
import {readOnly,useResource,type Loaded} from './data'
import {link} from './route'
import {JobNow,type RunRow} from './Run'
import type {Session} from '../generated/session'
import {useSession} from './Session'
import {Command,Resource,Said,Value,ready,when} from './shared'

type Item = InboxData['items'][number]
const KINDS:Record<Item['kind'],string> = {approve_plan:'▲ Plan to approve', run_plan:'▲ Plan to run', approve_states:'▲ States to approve', approve_change:'▲ Change to approve',
  blocker:'■ Blocker to decide', merge:'▲ Ready to merge', open_run:'▲ Open run'}

export function Inbox({project,query,revision}:{project?:string, query:string, revision:number}) {
  const loaded = useResource('inbox', 'inbox' + query, revision)
  return <section><h2>{readOnly ? 'What waits' : 'Needs you'} <small>{ready(loaded)?.count}</small></h2>
    <Resource of={loaded} title="Inbox">{inbox => {
      const items = inbox.items.filter(item => !project || item.project === project)
      if (!items.length) return <p className="dim">Nothing waits{!readOnly && ' for you'}. Plans and states to approve, changes to approve, blockers, changes ready to merge, open runs and plans to run appear here.</p>
      const projects = [...new Set(items.map(item => item.project))]
      return projects.map(id => <ProjectItems key={id} project={id} inbox={loaded} items={items.filter(item => item.project === id)} query={query} revision={revision}/>)
    }}</Resource>
  </section>
}

function ProjectItems({project,inbox,items,query,revision}:{project:string, inbox:Loaded<InboxData>, items:Item[], query:string, revision:number}) {
  const session = useSession(project,query,revision)
  const runs = ready(useResource('project', 'projects/' + encodeURIComponent(project) + query, revision))?.runs
  return <>{items.map(item => <WaitingItem key={keyOf(item)} item={item} inbox={inbox} session={ready(session)}
    row={runs?.find(run => run.run === item.run)}/>)}</>
}

// What an item is about, whatever its record or its kind becomes: a change that is approved stays the same item, to be merged.
const keyOf = (item:Item) => item.kind === 'blocker' ? item.record : item.plan ? item.kind + item.plan : item.run ?? item.task

function WaitingItem({item,inbox,row,session}:{item:Item, inbox:Loaded<InboxData>, row?:RunRow, session?:Session}) {
  const ids = {project:item.project, task:item.task, run:item.run ?? undefined, plan:item.plan ?? undefined, blocker:item.record ?? undefined}
  const facts:[string,ReactNode][] =[['Project', <Value of={item.project}/>], [item.plan ? 'Plan' : 'Task', <Value of={item.plan ?? item.task}/>],
    ['Run', <Value of={item.run}/>], ['Evidence or record', <Value of={item.record}/>], ['Reason', <Said text={item.reason}/>]]
  return <article>
    <div className="row"><strong className={item.kind === 'blocker' ? 'blocked' : 'attention'}>{KINDS[item.kind]}</strong>
      {item.plan ? <a href={link({screen:'plans', project:item.project})}>{item.project} · {item.plan} ↗</a> :
        <a href={link({screen:'project', project:item.project, task:item.task, run:item.run ?? undefined})}>{item.project} · {item.task} ↗</a>}</div>
    <p><Said text={item.reason}/></p>
    <p className="dim">Run <Value of={item.run}/> · Record <Value of={item.record}/> · Since <Value of={item.since} format={when}/> ·
      Decision by <Value of={item.decision_by}/></p>
    <JobNow of={item.job} refusal={item.refusal}/>
    <div className="controls">
      {(item.kind === 'approve_change' || item.kind === 'merge') && item.run &&
        <ChangeActions project={item.project} task={item.task} run={item.run} inbox={inbox} row={row} job={item.job} session={session}/>}
      {item.kind === 'approve_states' && <ActOnStates op="approveStates" read={inbox} ids={ids} facts={facts} session={session}/>}
      {item.kind === 'approve_plan' && <ActOnStates op="approvePlan" read={inbox} ids={ids} facts={facts} session={session}/>}
      {item.kind === 'run_plan' && <Act op="startPlan" ids={ids} facts={facts}/>}
      {item.kind === 'blocker' && item.record && <><Act op="decideBlockerRetry" ids={ids} facts={facts} session={session}/>
        <Act op="decideBlockerAbandon" ids={ids} facts={facts} session={session}/></>}
      {item.kind === 'open_run' && item.run && <><Act op="resumeRun" ids={ids} facts={facts} job={item.job}/><Act op="verifyRun" ids={ids} facts={facts} job={item.job}/></>}
      {item.command && <Command text={item.command} powershell={item.powershell}/>}
    </div>
  </article>
}
