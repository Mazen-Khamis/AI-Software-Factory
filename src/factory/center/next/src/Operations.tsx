// Live operations of a project (function map 3.2; FR-191, #149, #151): the runs that are open now with the job of their agent and
// the checks of GitHub, the plans with their budgets, the last stops with their reason, and how long the runs took. Everything is
// read again when the event stream of the server says that something moved.
import {useCallback} from 'react'
import type {Overview as OverviewData} from '../generated/overview'
import type {Portfolio} from '../generated/portfolio'
import type {Plans as PlansData} from '../generated/plans'
import type {Project} from '../generated/project'
import type {Workflow} from '../generated/workflow'
import {Availability,useShowPlanned} from './Availability'
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {Drawing} from './Drawing'
import {rowsOf,type Rows} from './Overview'
import {Budget,PLAN_STATES,Process,useLive} from './Plans'
import {link} from './route'
import {AgentJob,JobNow,NextStep,OnGitHub,State} from './Run'
import {Badge,LastStop,Light,Resource,Status,Value,either,ready,usd,when} from './shared'

type Place = {project:string, query:string}

// What no record measures yet, with its definition (concept V7): planned, and never a figure.
const PERFORMANCE = [['Cost per completed task','cost of all its runs and checks, failed attempts included'], ['Lead time','from the acceptance of a task to its merge'],
  ['First-pass rate','tasks whose first verification passed'], ['Time of the owner','minutes of review and decision per task'], ['Rework rate','tasks that needed another attempt after a verification']]

// All projects in one table, and the choice of one; then what is only planned.
export function AtAGlance({portfolio,overview,project,query}:Rows & {project?:string, query:string}) {
  const rows = rowsOf({portfolio,overview}), planned = useShowPlanned()
  const choice = (name:string, id?:string) => <a key={name} className="button" href={link({screen:'operations', project:id, query})} aria-current={project === id ? 'true' : undefined}>{name}</a>
  return <>
    {rows && rows.length > 1 && <nav className="controls" aria-label="Projects shown">{choice('All projects')}{rows.map(row => choice(row.project.id,row.project.id))}</nav>}
    <Card title="At a glance"><Resource of={either(portfolio,overview)} title="Projects">{() => !rows?.length ? <p className="dim">No project to show.</p> :
      <table><thead><tr>{['Project','State','Open runs','Merged','Decisions due','Last activity',...(readOnly ? [] : ['Session']),'Estimated USD'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
        <tbody>{rows.filter(row => !project || row.project.id === project).map(row => <Glance key={row.project.id} row={row} query={query} cost={ready(overview)?.projects?.find(one => one.project.id === row.project.id)?.estimated_cost_usd}/>)}</tbody></table>}</Resource></Card>
    {planned && <details className="planned-list"><summary>◌ Planned · performance</summary><Availability state="planned" text="no record measures these yet"/>
      <dl className="facts">{PERFORMANCE.map(([name,means]) => <div key={name}><dt>{name}</dt><dd>{means}</dd></div>)}</dl></details>}
  </>
}

type Row = Portfolio['projects'][number] | NonNullable<OverviewData['projects']>[number]

function Glance({row,query,cost}:{row:Row, query:string, cost?:number|string|null}) {
  const id = row.project.id, session = 'session' in row ? row.session : undefined
  return <tr><td><a href={link({screen:'operations', project:id, query})}>{id}</a></td><td><Light of={row.light}/></td><td className="number"><Value of={row.runs.open}/></td><td className="number"><Value of={row.runs.merged}/></td>
    <td className="number"><a href={link({screen:'decisions', project:id, query})}><Value of={Array.isArray(row.waiting) ? row.waiting.length : row.waiting}/></a></td><td><Value of={row.last_activity?.at} format={when}/></td>
    {!readOnly && <td>{!session ? <Value of={undefined}/> : <a href={link({screen:'session', project:id, query})}>{session.open ? <>◐ until <Value of={session.valid_until} format={when}/></> : '◇ none open'}</a>}</td>}
    <td className="number"><Value of={cost} format={value => typeof value === 'number' ? usd(value) : value}/></td></tr>
}

const pathOf = ({project}:Place) => 'projects/' + encodeURIComponent(project)

export function Operations({named,...place}:Place & {named:boolean}) {
  const {project,query} = place, of = named ? ' · ' + project : ''
  const state = useResource('project', pathOf(place) + query), plans = useResource('plans', pathOf(place) + '/plans' + query)
  const work = useResource('workflow', pathOf(place) + '/workflow' + query)
  const open = ready(state)?.runs?.filter(run => run.outcome === 'open')
  return <>
    <Card title={'At work now' + of} count={open?.length}><Resource of={state} title="Runs">{data => data.runs ? <AtWork runs={data.runs.filter(run => run.outcome === 'open')}/> :
      <p className="dim">The runs are not available: the core does not deliver them here.</p>}</Resource></Card>
    <div className="overview">
      <Card title={'Plans and budgets' + of} count={ready(plans)?.plans.length}><Resource of={plans} title="Plans">{data => <PlanLines plans={data.plans} place={place}/>}</Resource></Card>
      <Card title={'Recent stops' + of}><Resource of={work} title="Stops">{data => <Stops work={data} plans={ready(plans)?.plans ?? []}/>}</Resource></Card>
    </div>
    <Card title={'How long the runs took' + of}><Resource of={work} title="Runs">{data => <RunTimes work={data}/>}</Resource></Card>
  </>
}

function AtWork({runs}:{runs:Project['runs']}) {
  if (!runs.length) return <p className="dim">No run is open. A run appears here from its work order until its record.</p>
  return <table className="live"><thead><tr>{['Run','State',...(readOnly ? [] : ['Next','Agent job','On GitHub'])].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{runs.map(run => <tr key={run.run}>
      <td><Value of={run.run}/><br/><span className="dim">{run.task}{run.plan && ' · ' + run.plan} · ordered <Value of={run.ordered} format={when}/></span></td>
      <td><State run={run}/></td>
      {!readOnly && <><td><NextStep of={run.next}/><JobNow of={run.job} refusal={run.refusal}/></td><td><AgentJob of={run.agent_job}/></td>
        <td>{run.github ? <OnGitHub of={run.github}/> : <span className="dim">not asked yet</span>}</td></>}
    </tr>)}</tbody></table>
}

function PlanLines({plans,place}:{plans:PlansData['plans'], place:Place}) {
  if (!plans.length) return <p className="dim">No plan yet. A plan appears here once it is on the default branch.</p>
  return <>{plans.map(plan => <article key={plan.plan}>
    <div className="row"><a href={link({screen:'plans', ...place, plan:plan.plan})}>{plan.plan}</a><Badge tone={PLAN_STATES[plan.state.code]?.tone}>{PLAN_STATES[plan.state.code]?.word ?? plan.state.code}</Badge></div>
    <p>{plan.goal}</p>
    <Budget of={plan}/>
    {!readOnly && plan.state.code !== 'finished' && <Live plan={plan.plan} query={place.query}/>}
    <ul className="queue">{plan.tasks.map(task => <li key={task.id}>{task.id} · {task.purpose}<br/><Status of={task.status}/> <span className="dim">attempts {task.attempts} of {plan.attempts_max}
      {task.after.length > 0 && ' · after ' + task.after.join(', ')}</span></li>)}</ul></article>)}</>
}

const Live = ({plan,query}:{plan:string, query:string}) => <Process read={useLive(plan,query)}/>

// Why a task or a plan last stopped, latest first (ADR-0024).
function Stops({work,plans}:{work:Workflow, plans:PlansData['plans']}) {
  const tasks = work.requirements.flatMap(requirement => requirement.tasks)
  const found = [...tasks.map(task => ({of:task.id, stop:task.last_stop})), ...plans.map(plan => ({of:plan.plan, stop:plan.last_stop}))]
    .flatMap(({of,stop}) => stop ? [{of,stop}] : []).sort((a,b) => b.stop.at.localeCompare(a.stop.at))
  if (!found.length) return <p className="dim">No stop is known. When a task or a plan stops, its reason stands here.</p>
  return <>{found.map(({of,stop}) => <article key={of}><b>{of}</b><LastStop of={stop}/></article>)}</>
}

const SHOWN = 30                                             // runs in the chart; the table holds all

// One bar per ended run, in the order they started: the only series the records hold over time.
function RunTimes({work}:{work:Workflow}) {
  const runs = work.requirements.flatMap(requirement => requirement.tasks).flatMap(task => task.runs.map(run => ({...run, task:task.id})))
    .flatMap(run => run.started && typeof run.duration_seconds === 'number' ? [{...run, started:run.started, minutes:Math.round(run.duration_seconds / 6) / 10}] : [])
    .sort((a,b) => a.started.localeCompare(b.started))
  const bars = runs.slice(-SHOWN).map(run => ({name:run.started.slice(5,16).replace('T',' '), value:run.minutes, about:[run.run,run.task + ' · ' + run.outcome,run.minutes + ' minutes'].join('\n')}))
  const key = JSON.stringify(bars)
  const load = useCallback(async () => (await import('./bar-chart')).paint(bars,'minutes'),[key])
  if (!runs.length) return <p className="dim">No run has ended yet. Each ended run gets a bar here.</p>
  return <article>{!readOnly && <><p className="dim">Minutes per run, by the time it started (UTC){runs.length > SHOWN && ', the last ' + SHOWN}</p><Drawing load={load} label="Minutes per run" low/></>}
    <details open={readOnly || undefined}><summary>As a table · {runs.length} run(s)</summary><table><thead><tr>{['Started','Run','Task','Outcome','Minutes'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{runs.map(run => <tr key={run.run}><td><Value of={run.started} format={when}/></td><td><Value of={run.run}/></td><td>{run.task}</td><td><Status of={run.outcome}/></td><td>{run.minutes}</td></tr>)}</tbody></table></details></article>
}
