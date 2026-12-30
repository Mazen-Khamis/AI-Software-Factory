// The overview (F1): the lines of the portfolio with the session of each project, the proposals of the General Manager and
// the activity. Every status is a field of the answer; a missing one is "not available".
import type {Overview as OverviewData} from '../generated/overview'
import type {Portfolio} from '../generated/portfolio'
import type {Proposals as ProposalsData} from '../generated/proposals'
import {Card} from './Card'
import {readOnly,type Loaded} from './data'
import {link} from './route'
import {SessionLine} from './Session'
import {Command,Light,Resource,Value,Said,either,ready,usd,when} from './shared'

type Rows = {portfolio:Loaded<Portfolio>, overview:Loaded<OverviewData>}
type Events = NonNullable<OverviewData['activity']>['events']

export function rowsOf({portfolio,overview}:Rows) {
  return ready(portfolio)?.projects ?? ready(overview)?.projects
}

// Figures as the core counts them, each with its word; the tone says that a count above zero needs a look.
export function Figures({of}:{of:[name:string, value:number|undefined, tone?:string][]}) {
  return <dl className="totals">{of.map(([name,value,tone]) => <div key={name}><dt>{name}</dt>
    <dd className={value ? tone : undefined}>{value ?? <span className="dim">–</span>}</dd></div>)}</dl>
}

export function Totals({of}:{of?:Portfolio['totals']}) {
  if (!of) return null
  return <Figures of={[['Projects',of.projects], ['Wait for a decision',of.waiting,'attention'], ['Blockers',of.blockers,'blocked'],
    ['Projects blocked',of.by_status.blocked,'blocked'], ['Projects that need attention',of.by_status.attention,'attention']]}/>
}

// What the General Manager proposes (RC-017): ranked, with the fact the core found, the reason of its model, the evidence
// and the command the core prepared. Every command is text to copy, dismissing included: the page starts nothing.
export function Proposals({data,project}:{data?:ProposalsData, project?:string}) {
  const listed = data?.proposals?.filter(proposal => !project || proposal.project === project)
  const last = data?.last_run
  return <Card title="General Manager" count={listed?.length}>
    {!data && <p className="dim">Proposals not available. Refresh to retry.</p>}
    {data && <p>{last ? 'Last run ' + last.run + ' at ' + when(last.created) + ' · ' + last.outcome : 'The General Manager has not run yet.'}</p>}
    {listed?.length === 0 && <p>No open proposal.</p>}
    {listed?.map((proposal,index) => <details key={proposal.id ?? index}>
      <summary><b>{proposal.rank ?? '–'}</b> · <code>{proposal.project ?? 'portfolio'}</code> · {proposal.kind ?? 'kind not available'} ·
        since {proposal.since ? when(proposal.since) : 'not available'}<span>{when(proposal.fact ?? 'Fact not available')}</span></summary>
      <p>{when(proposal.reason ?? 'Reason not available')}</p>
      <p>Evidence · {proposal.evidence?.length ? proposal.evidence.map(item => <code key={item.ref}>{item.ref} </code>) : 'none'}</p>
      {proposal.command && <Command text={proposal.command} powershell={proposal.powershell}/>}
      {proposal.id && <Command text={'factory gm dismiss ' + proposal.id}/>}
    </details>)}
  </Card>
}

export function Lines({portfolio,overview,screen,project,query}:Rows & {screen:string, project?:string, query:string}) {
  const rows = rowsOf({portfolio,overview})?.filter(row => !project || row.project.id === project)
  const totals = ready(portfolio)?.totals.projects ?? ready(overview)?.totals?.projects
  const entries = ready(overview)?.projects
  return <Card title={screen === 'mission' ? 'Project lines' : 'Projects'} count={totals}>
    <Resource of={either(portfolio,overview)} title="Projects">{() => <>
      {rows?.length === 0 && <p className="dim">No project to show.{!readOnly && ' Register a project to see its work here.'}</p>}
      {rows?.map(row => {
        const id = row.project.id
        const entry = entries?.find(item => item.project.id === id)
        return <article key={id}>
          <div className="row"><a href={link({screen:'project', project:id})}>{id} ↗</a><Light of={row.light}/></div>
          <p><Said text={row.light?.text ?? 'Reason not available'}/></p>
          <div className="rail"><span>{row.runs.open} open</span><i/><span>{row.runs.merged} merged</span></div>
          {'setup' in row && screen === 'projects' && <p>
            Setup · <Value of={row.setup.init?.result}/><br/>Environment · <Value of={row.setup.doctor?.result}/></p>}
          {screen === 'costs' && <p>Estimated cost (USD), not billed · <Value of={entry?.estimated_cost_usd} format={value => typeof value === 'number' ? usd(value) : String(value)}/></p>}
          {screen === 'evidence' && <p>Checks passed · <Value of={entry?.summary?.evidence.passed}/> · Failed · <Value of={entry?.summary?.evidence.failed}/></p>}
          {screen === 'mission' && <SessionLine project={id} query={query}/>}
        </article>
      })}
    </>}</Resource>
  </Card>
}

const LATEST = 8                                             // what an overview shows of the activity

export function Activity({portfolio,overview,project,latest}:Rows & {project?:string, latest?:boolean}) {
  const events:Events|undefined = ready(portfolio)?.activity.events ?? ready(overview)?.activity?.events
  const listed = events?.filter(event => !project || event.project === project)
  return <Card title="Recent activity">
    <Resource of={either(portfolio,overview)} title="Activity">{() => <>
      {!listed && <p className="dim">Activity not available: the answer holds no events.</p>}
      {listed?.length === 0 && <p className="dim">No events recorded yet.</p>}
      {listed?.slice().sort((a,b) => b.at.localeCompare(a.at)).slice(0,latest ? LATEST : undefined).map(event => <article key={event.project + event.record}>
        <code>{event.project} · {when(event.at)}</code><p><Said text={event.text}/></p></article>)}
      {latest && listed && listed.length > LATEST && <p><a href={link({screen:'activity', project})}>All {listed.length} events →</a></p>}
    </>}</Resource>
  </Card>
}
