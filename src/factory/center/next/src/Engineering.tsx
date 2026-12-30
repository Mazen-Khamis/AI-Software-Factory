// The chain of every task of a project in nine links, from its intent to its merge (function map 3.3; FR-120, FR-161), as the
// resource `lifecycle` gives it: whether the record of a link is there, the record itself, who signed, and the earlier ones.
import {Fragment,useState} from 'react'
import type {Entry,Lifecycle,Link} from '../generated/lifecycle'
import {Availability,useShowPlanned} from './Availability'
import {Card} from './Card'
import {LinkContent} from './LinkContent'
import {readOnly,useResource} from './data'
import {PLAN_STATES} from './Plans'
import {link,type Route} from './route'
import {SignerMark,type Signer} from './Signer'
import {Badge,Resource,Said,Status,Value,short,usd,when} from './shared'

export type Task = Lifecycle['tasks'][number]
export type Place = {project:string, task:string, query:string}

// A link that is planned as a whole is not here: `Availability` draws it.
export const LINK_STATES:Record<Exclude<Link['state'],'planned'>,string> = {
  recorded:'● Recorded', not_yet:'○ Not yet', absent:'– Absent', stale:'■ Stale', invalid:'✕ Invalid'
}
export const SIGNERS:Record<NonNullable<Entry['signer']>['kind'],Signer> = {human_key:'human', session:'session', plan_grade_1:'plan'}

// What a record can say beside its identifier, its result and its time; a field its kind does not have is left out.
const FIELDS:[keyof Entry, string, ((value:never) => string)?][] = [['role','by role'], ['attempt','attempt'], ['files','test files'], ['state','state',short],
  ['commit','commit',short], ['evidence','covers'], ['pull_request','pull request'], ['findings','findings'], ['blocking','blocking'],
  ['model','model'], ['duration_seconds','seconds'], ['estimated_cost_usd','estimated USD',usd]]

export function Engineering({project,query,task}:{project?:string, query:string, task?:string}) {
  const loaded = useResource('lifecycle', project && 'projects/' + encodeURIComponent(project) + '/lifecycle' + query)
  if (!project) return <NoProject title="Chains"/>
  return <Card title={'Chains of ' + project}>
    <Resource of={loaded} title={'Chains of ' + project}>{data => <>
      {data.unreadable.map(text => <p key={text} role="alert">▲ <Said text={text}/></p>)}
      {data.tasks.map((row,index) => <Chain key={row.id} row={row} open={task ? row.id === task : index === 0} place={{project, task:row.id, query}}/>)}
      {!data.tasks.length && <p className="dim">No task yet. The chain of a task appears here once the task or its draft exists.</p>}
    </>}</Resource>
  </Card>
}

// One task; closed, it still names the links that no longer count.
function Chain({row,open,place}:{row:Task, open:boolean, place:Place}) {
  const planned = useShowPlanned()
  const [opened,opens] = useState(open)                    // what a link holds is read once its task is open
  return <details className="chain" open={open || undefined} onToggle={event => { if (event.currentTarget.open) opens(true) }}>
    <summary>{row.id} · {row.requirement ?? 'no requirement'} · {row.status ? <Status of={row.status}/> : 'no status'}
      {row.links.map(one => noLongerCounts(one) && <Fragment key={one.id}> · {one.id} <LinkState of={one.state}/></Fragment>)}</summary>
    <table><thead><tr>{['Link','State','Record'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{row.links.filter(one => planned || one.state !== 'planned').map(one => <tr key={one.id}>
        <th scope="row">{one.id}</th>
        <td>{one.state === 'planned' ? <Availability state="planned" text={one.reason ?? 'no source delivers this yet'}/> :
          <><LinkState of={one.state}/>{one.reason && <p className="dim">{noLongerCounts(one) && 'Does not count: '}<Said text={one.reason}/></p>}</>}</td>
        <td><Records of={one.current} link={one.id} place={place}/>
          {opened && <LinkContent link={one} row={row} place={place}/>}
          {one.history.length > 0 && <details><summary>Earlier · {one.history.length}</summary><Records of={one.history} link={one.id} place={place}/></details>}
          {one.planned.map(part => <div key={part.id}><Availability state="planned" text={'only a part of this link: ' + part.text}/></div>)}</td>
      </tr>)}</tbody></table>
  </details>
}

export const NoProject = ({title}:{title:string}) => <Card title={title}><p>No project is chosen. The chains belong to one project: choose it in the navigation.</p></Card>

const noLongerCounts = (one:Link):one is Link & {state:'stale'|'invalid'} => one.state === 'stale' || one.state === 'invalid'

export function LinkState({of}:{of:keyof typeof LINK_STATES}) {
  return <Badge tone={of}>{LINK_STATES[of]}</Badge>
}

export function Records({of,link:name,place}:{of:Entry[], link:Link['id'], place:Place}) {
  return of.map((entry,index) => {
    const to = screenOf(name,entry,place), id = <Value of={entry.id} format={short}/>
    return <p key={index}>{to ? <a href={link(to)}>{id}</a> : id}{entry.result && <> <Result of={entry.result}/></>}
      {entry.at && <> · {when(entry.at)}</>}{entry.signer && <> · <SignerMark of={SIGNERS[entry.signer.kind]}/></>}
      {entry.approval !== undefined && <Approved by={entry.approval}/>}
      <br/><span className="dim">{FIELDS.filter(([key]) => entry[key] !== undefined).map(([key,label,format],at) => <span key={key}>
        {at > 0 && ' · '}{label} {entry[key] === null ? 'not available' : <Value of={entry[key]} format={format}/>}</span>)}</span></p>
  })
}

// The word of the record: the state of a plan is said as in Plans, every other word as it is.
function Result({of}:{of:string}) {
  const plan = Object.hasOwn(PLAN_STATES,of) ? PLAN_STATES[of as keyof typeof PLAN_STATES] : undefined
  return plan ? <Badge tone={plan.tone}>{plan.word}</Badge> : <Status of={of.replaceAll('_',' ')}/>
}

// The approval of the states of an artifact; null where no approval covers the state.
function Approved({by}:{by:NonNullable<Entry['approval']>|null}) {
  return by ? <> · approved <SignerMark of={SIGNERS[by.signer.kind]}/> <Value of={by.id}/> · {when(by.at)}</> : <> · no approval covers it</>
}

// The screen that shows the record in its place; the public view holds no draft.
function screenOf(name:Link['id'], entry:Entry, {project,task,query}:Place):Partial<Route>|undefined {
  if (name === 'intent') return readOnly ? undefined : {screen:'drafts', project, task:entry.id, query}
  if (name === 'plan' || name === 'review') return {screen:'plans', project, query}
  return {screen:'project', project, task, run:entry.run ?? (name === 'code' ? entry.id : undefined), query}
}
