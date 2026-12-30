// The overview of the workspace (FR-201): what the core counts, the next step, the projects as folders and the memory. A part whose
// source cannot be read says so and shows no figure (FR-161). The public view has neither the memory nor what is read with it.
import type {ReactNode} from 'react'
import type {Memory as MemoryData} from '../generated/memory'
import type {Portfolio} from '../generated/portfolio'
import type {Proposals as ProposalsData} from '../generated/proposals'
import {Availability,PartNotes,partOf,sourceOf,stateOf,useShowPlanned,type Part} from './Availability'
import {Card} from './Card'
import {oneProject,readOnly,useResource,type Loaded} from './data'
import {Icon} from './Icon'
import {Inbox} from './Inbox'
import {Memory} from './Memory'
import {FACTORY_CORE} from './navigation'
import {Activity,Proposals,rowsOf,type Rows} from './Overview'
import {link} from './route'
import {SessionLine} from './Session'
import {Signatures} from './Signatures'
import {Facts,Light,Resource,Said,Value,either,ready,usd} from './shared'

type Sum = MemoryData['totals']['cost']['day']
type Tile = {name:string, value?:ReactNode, part:Part|undefined, tone?:string|false, under?:string, to?:string}

export function Workspace({portfolio,overview,proposals,projects,query}:Rows & {proposals:Loaded<ProposalsData>, projects:string[], query:string}) {
  const memory = useResource('memory', readOnly ? undefined : 'memory' + query)
  return <>
    <Counts {...{portfolio,overview,memory,query}}/>
    <div className="overview">
      <div><Inbox query={query} overview/><Folders {...{portfolio,overview,memory,query}}/></div>
      <div>{!readOnly && <Proposals of={proposals}/>}<Signatures projects={projects} query={query} source={sourceOf(either(portfolio,overview))}/></div>
    </div>
    <Memory query={query}/>
    <Activity {...{portfolio,overview}} latest/>
  </>
}

type Sources = Rows & {memory:Loaded<MemoryData>, query:string}

function Counts({portfolio,overview,memory,query}:Sources) {
  const counted = ready(portfolio)?.totals ?? ready(overview)?.totals, blockers = ready(portfolio)?.totals.blockers
  const sums = ready(memory)?.totals, lines = sourceOf(either(portfolio,overview)), cost = partOf(memory,'cost')
  const tiles:Tile[] = [
    {name:'Projects', value:counted?.projects, part:lines, to:link({screen:'projects', query})},
    {name:'Decisions due', value:counted?.waiting, part:lines, tone:!!counted?.waiting && 'attention', to:link({screen:'decisions', query})},
    ...(oneProject() ? [] : [{name:'Blockers', value:blockers, part:sourceOf(portfolio), tone:!!blockers && 'blocked'}]),      // only the portfolio counts them
    ...(readOnly ? [] : [{name:'Requirements', value:sums?.requirements, part:partOf(memory,'requirements')},
      {name:'Cost today', value:<Cost of={sums?.cost.day}/>, part:cost, under:underOf(sums?.cost.day)},
      {name:'Cost this month', value:<Cost of={sums?.cost.month}/>, part:cost, under:underOf(sums?.cost.month)}])
  ]
  return <><dl className="totals">{tiles.map(({name,value,part,tone,under,to}) => <div key={name}><dt>{to ? <a href={to}>{name}</a> : name}</dt>
    {!part ? <dd className="small" role="status">Loading…</dd> : part.state !== 'available' ? <dd className="small"><Availability state={stateOf(part)}/></dd> :
      <dd className={tone || undefined}>{value ?? <Value of={undefined}/>}{under && <small>{under}</small>}</dd>}</div>)}</dl>
    <PartNotes of={tiles.map(({name,part}) => [name,part])}/></>
}

const Cost = ({of}:{of?:Sum}) => of?.estimated_cost_usd == null ? <small className="dim">no estimate</small> : <>{usd(of.estimated_cost_usd)}</>
// An estimate, and only of the uses, runs and answers of a manager alike, that have one: the sum is then a lower bound.
const underOf = (of?:Sum) => of && 'USD, estimated · ' + of.runs + (of.runs === 1 ? ' use' : ' uses') + ' of a model' + (of.without_estimate ? ', ' + of.without_estimate + ' without an estimate' : '')

// Every project as a folder that opens it, and every registered folder that is no project the core can read, with its reason. The
// factory itself is planned: once, with the reason of the core where the registry holds its clone.
function Folders({portfolio,overview,memory,query}:Sources) {
  const rows = rowsOf({portfolio,overview}), listed = readOnly ? [] : ready(portfolio)?.errors ?? []
  const planned = useShowPlanned(), core = listed.find(one => one.code === 'factory_itself'), errors = listed.filter(one => one.code !== 'factory_itself')
  return <Card title="Projects"><Resource of={either(portfolio,overview)} title="Projects">{() => <>
    {!rows?.length && !errors.length && <p><Availability state="no_data" text="no project is registered yet"/>{!readOnly && <> <a href={link({screen:'projects', query})}>How to register one →</a></>}</p>}
    <div className="folders">
      {rows?.map(row => <Folder key={row.project.id} row={row} memory={memory} query={query}/>)}
      {errors.map(({folder,text}) => <article key={folder}><h3><Icon of="projects"/>{folder}</h3>
        <Availability state="unavailable"/> <Said text={text}/></article>)}
      {planned && <article><h3><Icon of="projects"/>{FACTORY_CORE.name}</h3>
        <Availability state="planned" text={FACTORY_CORE.waits}/>{core && <p><Said text={core.text}/></p>}</article>}
    </div></>}</Resource></Card>
}

type Row = NonNullable<ReturnType<typeof rowsOf>>[number]

function Folder({row,memory,query}:{row:Row, memory:Loaded<MemoryData>, query:string}) {
  const {id} = row.project, own = ready(memory)?.projects.find(one => one.project === id)
  // Why the memory lacks this project stands once, above the folders.
  const held = (value:ReactNode) => own ? value : memory.state === 'loading' ? 'Loading…' : <Availability state="unavailable"/>
  return <article><div className="row"><h3><Icon of="projects"/><a href={link({screen:'project', project:id, query})}>{id}</a></h3><Light of={row.light}/></div>
    <p><Said text={row.light?.text ?? 'Reason not available'}/></p>
    <Facts rows={[
      ...('waiting' in row ? [['Decisions due', <Value of={(row as Portfolio['projects'][number]).waiting.length}/>]] as [string,ReactNode][] : []),
      ['Runs', <><Value of={row.runs.open}/> open · <Value of={row.runs.merged}/> merged</>],
      ...(readOnly ? [] : [['Requirements', held(<Value of={own?.requirements}/>)], ['Cost', held(<><Cost of={own?.cost.day}/> today · <Cost of={own?.cost.month}/> this month</>)]] as [string,ReactNode][])]}/>
    <SessionLine project={id} query={query}/>
  </article>
}
