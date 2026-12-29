// What is known of a run while it goes on (issue #149): its next step, the job of this server that works on it, the job of
// its agent and what GitHub says. Every state has a shape, a word and a colour; what is not known yet says why. The public
// view shows no next step and no job (FR-166).
import {useEffect,type ReactNode} from 'react'
import type {Project} from '../generated/project'
import {operations,type Op} from './actions'
import {followJob,readOnly} from './data'
import {Command,Next,Said,Value,short,useRefresh,when} from './shared'

export type RunRow = Project['runs'][number]
export type ServerJob = RunRow['job']

const WHO = {owner:'▲ The owner', agent:'● The agent', github:'● GitHub', factory:'● The factory'}
const AGENT = {queued:['◇ Queued','attention'], running:['● Running','running'], finished:['● Finished','finished'], failed:['■ Failed','failed'], unknown:['◇ Unknown','dim']}
const PHASES:Record<NonNullable<RunRow['phase']>,[string,string]> = {agent:['● At the agent','running'], verification:['● In verification','running'],
  ready_for_review:['▲ Change to approve','attention'], needs_decision:['■ Needs a decision','blocked'], ready_to_merge:['▲ Ready to merge','attention'],
  merged:['● Merged','ok'], rejected:['■ Rejected','blocked'], ended:['■ Ended','blocked'], closed:['◇ Closed','dim']}

const labelOf = (operation:string) => operations[operation as Op]?.label ?? operation

// Why the server or the core would refuse this operation now, because a job works on the same run, task or project.
export function blockedBy(job:ServerJob, op:Op) {
  if (!job?.blocks.includes(op)) return undefined
  return job.plan ? `the plan ${job.plan} runs and follows it` : `the job ${job.job} works on it: ${labelOf(job.operation)}`
}

export function NextStep({of}:{of:RunRow['next']}) {
  if (readOnly) return null
  if (!of) return <Value of={undefined}/>
  return <div>{of.who && <strong className={of.who === 'owner' ? 'attention' : 'running'}>{WHO[of.who]}</strong>} <Said text={of.text}/>
    {of.command && <p><Command text={of.command} powershell={of.powershell}/></p>}</div>
}

// The job of this server on the row, followed until it ends: then the page is read again and its actions are free. Without one,
// how the last one was refused, as the server keeps it (issue #173); nothing when there is neither.
export function JobNow({of,refusal}:{of:ServerJob, refusal?:RunRow['refusal']}) {
  const refresh = useRefresh(), job = of?.job
  useEffect(() => readOnly || !job ? undefined : followJob('jobs/' + job, state => { if (state.state !== 'running') refresh() }),[job])
  if (readOnly) return null
  if (!of) return refusal ? <Refused of={refusal}/> : null
  return <p><strong className="running">● Works here now</strong> · {of.plan ? <>plan <Value of={of.plan}/></> :
    <>{labelOf(of.operation)} · job <Value of={of.job}/> · since <Value of={of.started} format={when}/></>}</p>
}

function Refused({of}:{of:NonNullable<RunRow['refusal']>}) {
  return <div role="alert"><strong className="blocked">■ {labelOf(of.operation)}: {of.outcome}</strong> · job <Value of={of.job}/> · ended <Value of={of.ended}/>
    {of.error && <p><Said text={of.error.text}/> <code>{of.error.code}</code></p>}<Next of={of.next}/></div>
}

export function AgentJob({of}:{of:RunRow['agent_job']}) {
  if (readOnly) return null
  if (!of) return <Value of={of}/>
  const [word,tone] = AGENT[of.state]
  return <div><strong className={tone}>{word}</strong>{of.since && <> · since <Value of={of.since} format={when}/></>}
    {of.text && <><br/><span className="dim"><Said text={of.text}/></span></>}{of.url && <><br/><Outside url={of.url}>Job on GitHub ↗</Outside></>}</div>
}

// The pull request and its checks as GitHub said them last, with the age of the answer while it is not current.
export function OnGitHub({of}:{of:RunRow['github']}) {
  if (readOnly || !of) return null
  const pull = of.pull_request
  return <div>
    {pull && <p>Pull request {pull.url ? <Outside url={pull.url}>#{pull.number} {pull.state} ↗</Outside> : <>#{pull.number} {pull.state}</>}</p>}
    {of.checks?.map(check => <p key={check.name}><code>{check.name}</code> {check.url ? <Outside url={check.url}>{check.state} ↗</Outside> : check.state}</p>)}
    {of.stale && <strong className="attention">▲ Not current · {age(of.age_seconds)} old</strong>}
    {of.text && <p className="dim"><Said text={of.text}/></p>}
  </div>
}

function Outside({url,children}:{url:string, children:ReactNode}) {
  return <a href={url} target="_blank" rel="noreferrer">{children}</a>
}

const age = (seconds?:number|null) => seconds == null ? 'unknown time' : seconds < 120 ? seconds + ' s' : Math.round(seconds / 60) + ' min'

// What the work order fixed, known from the first second on.
export function Ordered({of}:{of:Pick<RunRow,'plan'|'attempt'|'ordered'|'limits'|'branch'>}) {
  return <div>{of.plan && <>Plan <Value of={of.plan}/><br/></>}Attempt <Value of={of.attempt}/> · ordered <Value of={of.ordered} format={when}/><br/>
    Limits {of.limits ? <code>{of.limits.time_minutes} minutes · {of.limits.turns} turns</code> : <Value of={undefined}/>}<br/>Branch <Value of={of.branch}/></div>
}

export function State({run}:{run:RunRow}) {
  const [word,tone] = run.phase ? PHASES[run.phase] : [run.outcome,run.outcome]
  return <strong className={tone}>{word}</strong>
}

// A value of the records, or why it is not there yet; "-" is how the table of runs says that there is none.
export function Known({of,why,format}:{of?:string|null, why?:string, format?:(value:string) => string}) {
  return (of === '-' || of == null) && why ? <span className="dim">{why}</span> : <Value of={of === '-' ? null : of} format={format}/>
}
