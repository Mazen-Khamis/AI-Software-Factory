// The inbox (F1, F4): what waits for the human, each item with its reason, its evidence and the control that acts on it;
// the command of the core stays beside it as text (IR-021). The session of the item's project decides whether a control
// of the owner's authority is live (FR-174, FR-192).
import type {ReactNode} from 'react'
import type {Inbox as InboxData} from '../generated/inbox'
import {Act,ActOnStates} from './Act'
import {ChangeActions} from './Change'
import {Brief} from './Brief'
import {Card} from './Card'
import {readOnly,useResource,type Loaded} from './data'
import {link} from './route'
import {JobNow,type RunRow} from './Run'
import type {Session} from '../generated/session'
import {useSession} from './Session'
import {Badge,Command,Resource,Said,Value,ready,when} from './shared'

type Item = InboxData['items'][number]
const KINDS:Record<Item['kind'],string> = {approve_plan:'▲ Plan to approve', run_plan:'▲ Plan to run', approve_states:'▲ States to approve', approve_change:'▲ Change to approve',
  blocker:'■ Blocker to decide', merge:'▲ Ready to merge', open_run:'▲ Open run'}

// Every item with its controls and its brief; on an overview the first one so, as the next step, and a line for each other.
export function Inbox({project,query,overview}:{project?:string, query:string, overview?:boolean}) {
  const loaded = useResource('inbox', 'inbox' + query)
  const title = overview && !readOnly ? 'Next step' : readOnly ? 'What waits' : 'Needs you'
  const ofScope = (inbox:InboxData) => inbox.items.filter(item => !project || item.project === project)
  return <Card title={title} count={overview || loaded.state !== 'ready' ? undefined : ofScope(loaded.data).length}>
    <Resource of={loaded} title="Inbox">{inbox => {
      const items = ofScope(inbox)
      if (!items.length) return <p className="dim">Nothing waits{!readOnly && ' for you'}. Plans and states to approve, changes to approve, blockers, changes ready to merge, open runs and plans to run appear here.</p>
      const full = overview ? items.slice(0,1) : items, rest = overview ? items.slice(1) : []
      const projects = [...new Set(full.map(item => item.project))]
      return <>{projects.map(id => <ProjectItems key={id} project={id} inbox={loaded} items={full.filter(item => item.project === id)} query={query} open={!overview}/>)}
        {rest.length > 0 && <article><h3>Then, in the order of the core</h3><ul className="queue">{rest.map(item => <li key={keyOf(item)}>
          <Badge tone={toneOf(item)}>{KINDS[item.kind]}</Badge> <a href={link({screen:'decisions', project:item.project, query})}>{item.project} · {item.plan ?? item.task}</a>
          <br/><span className="dim"><Said text={item.reason}/></span></li>)}</ul></article>}</>
    }}</Resource>
  </Card>
}

type ItemsProps = {project:string, inbox:Loaded<InboxData>, items:Item[], query:string, open:boolean}

function ProjectItems({project,inbox,items,query,open}:ItemsProps) {
  const session = useSession(project,query)
  const runs = ready(useResource('project', 'projects/' + encodeURIComponent(project) + query))?.runs
  return <>{items.map(item => <WaitingItem key={keyOf(item)} item={item} {...{inbox,query,open}} session={ready(session)}
    row={runs?.find(run => run.run === item.run)}/>)}</>
}

const toneOf = (item:Item) => item.kind === 'blocker' ? 'blocked' : 'attention'

// What an item is about, whatever its record or its kind becomes: a change that is approved stays the same item, to be merged.
const keyOf = (item:Item) => item.kind === 'blocker' ? item.record : item.plan ? item.kind + item.plan : item.run ?? item.task

function WaitingItem({item,inbox,query,open,row,session}:{item:Item, query:string, open:boolean, inbox:Loaded<InboxData>, row?:RunRow, session?:Session}) {
  const ids = {project:item.project, task:item.task, run:item.run ?? undefined, plan:item.plan ?? undefined, blocker:item.record ?? undefined}
  const facts:[string,ReactNode][] =[['Project', <Value of={item.project}/>], [item.plan ? 'Plan' : 'Task', <Value of={item.plan ?? item.task}/>],
    ['Run', <Value of={item.run}/>], ['Evidence or record', <Value of={item.record}/>], ['Reason', <Said text={item.reason}/>]]
  return <article>
    <div className="row"><Badge tone={toneOf(item)}>{KINDS[item.kind]}</Badge>
      {item.plan ? <a href={link({screen:'plans', project:item.project})}>{item.project} · {item.plan} ↗</a> :
        <a href={link({screen:'project', project:item.project, task:item.task, run:item.run ?? undefined})}>{item.project} · {item.task} ↗</a>}</div>
    <p><Said text={item.reason}/></p>
    <p className="dim">Run <Value of={item.run}/> · Record <Value of={item.record}/> · Since <Value of={item.since} format={when}/> ·
      Decision by <Value of={item.decision_by}/></p>
    <JobNow of={item.job} refusal={item.refusal}/>
    <Brief item={item} query={query} open={open}/>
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
