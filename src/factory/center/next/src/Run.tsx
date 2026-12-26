// What is known of a run while it goes on (issue #149): its next step, the job of this server that works on it, the job of
// its agent and what GitHub says. Every state has a shape, a word and a colour; what is not known yet says why. The public
// view shows no next step and no job (FR-166).
import type {ReactNode} from 'react'
import type {Project} from '../generated/project'
import {operations,type Op} from './actions'
import {readOnly} from './data'
import {Command,Value,short,when} from './shared'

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
  return <div>{of.who && <strong className={of.who === 'owner' ? 'attention' : 'running'}>{WHO[of.who]}</strong>} {of.text}
    {of.command && <p><Command text={of.command} powershell={of.powershell}/></p>}</div>
}

// The job of this server on the row; nothing when none works on it.
export function JobNow({of}:{of:ServerJob}) {
  if (readOnly || !of) return null
  return <p><strong className="running">● Works here now</strong> · {of.plan ? <>plan <Value of={of.plan}/></> :
    <>{labelOf(of.operation)} · job <Value of={of.job}/> · since <Value of={of.started} format={when}/></>}</p>
}

export function AgentJob({of}:{of:RunRow['agent_job']}) {
  if (readOnly) return null
  if (!of) return <Value of={of}/>
  const [word,tone] = AGENT[of.state]
  return <div><strong className={tone}>{word}</strong>{of.since && <> · since <Value of={of.since} format={when}/></>}
    {of.text && <><br/><span className="dim">{of.text}</span></>}{of.url && <><br/><Outside url={of.url}>Job on GitHub ↗</Outside></>}</div>
}

// The pull request and its checks as GitHub said them last, with the age of the answer while it is not current.
export function OnGitHub({of}:{of:RunRow['github']}) {
  if (readOnly || !of) return null
  const pull = of.pull_request
  return <div>
    {pull && <p>Pull request {pull.url ? <Outside url={pull.url}>#{pull.number} {pull.state} ↗</Outside> : <>#{pull.number} {pull.state}</>}</p>}
    {of.checks?.map(check => <p key={check.name}><code>{check.name}</code> {check.url ? <Outside url={check.url}>{check.state} ↗</Outside> : check.state}</p>)}
    {of.stale && <strong className="attention">▲ Not current · {age(of.age_seconds)} old</strong>}
    {of.text && <p className="dim">{of.text}</p>}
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
