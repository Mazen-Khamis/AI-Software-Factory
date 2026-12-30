// Plans (F3; IR-032, RC-016, RC-019, FR-191): per project each plan with its team, its tasks, the chain of attempts and the
// budget used against the budget; its state with the next step, as the core reads it from the records (FR-164, issue #148),
// and beside it the process of this server, read every few seconds; start, pause with a reason, resume and approve as
// writes of IR-035, each disabled with the reason where the state has no use for it. Decided nowhere here.
import type {ReactNode} from 'react'
import {useEffect,useState} from 'react'
import type {Plans as PlansData} from '../generated/plans'
import type {PlanLive} from '../generated/plan-live'
import {Act,ActOnStates} from './Act'
import type {Op} from './actions'
import {Card} from './Card'
import {answered,fetchEnvelope,readOnly,useResource,type Loaded} from './data'
import {link} from './route'
import type {Session} from '../generated/session'
import {useSession} from './Session'
import {SignerMark,signerOf} from './Signer'
import {Badge,Command,LastStop,Resource,Said,Value,ready,usd,when} from './shared'

type Plan = PlansData['plans'][number]
type Attempt = Plan['tasks'][number]['runs'][number]
export const LIVE_INTERVAL = 3000                            // ms between two reads of the live state of a plan
export const LIVE_PATIENCE = 10000                           // ms without an answer after which the page says so

function budgetText(plan:Plan) {
  const cost = plan.used.cost_usd !== null && plan.budget.cost_usd !== null ? ' · ' + usd(plan.used.cost_usd) + ' of ' + usd(plan.budget.cost_usd) + ' USD' : ''
  return plan.used.minutes + ' of ' + plan.budget.minutes + ' minutes' + cost + ' · ' + plan.used.runs + ' runs · ' + plan.used.role_runs + ' role runs'
}

// The budget as two bars, each with its numbers in words: a bar that is full or over is the core's to judge, not the page's.
export function Budget({of:{used,budget}}:{of:Plan}) {
  const known = used.cost_usd !== null && budget.cost_usd !== null
  return <dl className="budget">
    <div><dt>Time</dt><dd><meter min={0} max={budget.minutes} value={used.minutes} aria-label="Time"/> {used.minutes} of {budget.minutes} minutes</dd></div>
    <div><dt>Estimated cost</dt><dd>{known ? <><meter min={0} max={budget.cost_usd!} value={used.cost_usd!} aria-label="Estimated cost"/> {usd(used.cost_usd!)} of {usd(budget.cost_usd!)} USD</> :
      <span className="dim">not available</span>}</dd></div></dl>
}

// Each state of a plan as shape, word and colour together (skill command-center-ui).
export const PLAN_STATES:Record<Plan['state']['code'],{word:string, tone:string}> = {
  finished:{word:'● Finished', tone:'ok'}, in_progress:{word:'● In progress', tone:'ok'},
  not_approved:{word:'▲ Waits for the approval of the plan', tone:'attention'}, not_started:{word:'▲ Approved, never started', tone:'attention'},
  waits_for_approval:{word:'▲ Waits for the approval of a change', tone:'attention'}, ready_to_merge:{word:'▲ Change ready to merge', tone:'attention'},
  ready_to_continue:{word:'▲ Tasks left to run', tone:'attention'}, waits:{word:'▲ Waits', tone:'attention'}, paused:{word:'▲ Paused', tone:'attention'},
  blocked:{word:'■ Blocked, needs a decision', tone:'blocked'}, budget_exceeded:{word:'■ Over budget, needs a decision', tone:'blocked'}
}

// Why the state of the plan has no use for an operation; none where it has one. The core checks everything again.
export function blockedBy({state,paused_by_control:control}:Plan, running:boolean):Partial<Record<Op,string>> {
  const over = state.code === 'finished' ? 'The plan is finished.' : undefined
  const unapproved = state.code === 'not_approved' ? 'The plan is not approved.' : undefined
  return {
    approvePlan:over ?? (state.can_approve ? undefined : 'The plan is approved in its current states.'),
    startPlan:over ?? unapproved ?? (running ? 'A process of this server runs the plan already.' : control ? 'The plan is paused: resume it first.' :
      state.can_run ? undefined : 'Nothing of the plan can run now: see its state.'),
    pausePlan:over ?? unapproved ?? (control ? 'The plan is paused already.' : undefined),
    resumePlan:over ?? (control ? undefined : state.code === 'budget_exceeded' ? 'Its budget stops the plan: decide the blocker.' : 'The plan is not paused.')
  }
}

function reviewsText(attempt:Attempt) {
  if (!attempt.reviews.length) return '–'
  return attempt.reviews.map(review => review.role + ': ' + review.verdict + ' · ' + review.findings.length + ' finding(s) · ' + review.model).join('; ')
}

// The process of this server that runs a plan (FR-191): read again every LIVE_INTERVAL; the snapshot is read once.
// Whatever comes back, and nothing within LIVE_PATIENCE as well, ends the asking (issue #178): it is an answer or a problem.
export function useLive(plan:string, query:string) {
  const [live,set] = useState<{live:PlanLive}|{problem:string}>()
  useEffect(() => {
    let timer:ReturnType<typeof setTimeout>|undefined, stopped = false
    const look = async () => {
      const late = setTimeout(() => { if (!stopped) set({problem:'the server has not answered yet; the page goes on asking'}) },LIVE_PATIENCE)
      const read = await fetchEnvelope('plans/' + plan + '/live' + query).then(
        envelope => answered(envelope) ? {live:envelope.data as unknown as PlanLive} : {problem:envelope.error?.text ?? 'the server gave no reason'},
        problem => ({problem:'no answer of the server: ' + String(problem?.message ?? problem)}))
      clearTimeout(late)
      if (stopped) return
      set(read)
      if (!readOnly) timer = setTimeout(look,LIVE_INTERVAL)
    }
    look()
    return () => { stopped = true; clearTimeout(timer) }
  },[plan,query])
  return live
}

// Where the plan is, from the records: whichever process ran it, and whatever this server remembers.
function State({plan}:{plan:Plan}) {
  const {code,text,command,powershell,waits_for_owner} = plan.state
  return <><p><Badge tone={PLAN_STATES[code]?.tone}>{PLAN_STATES[code]?.word ?? code}</Badge>{waits_for_owner && ' · waits for the owner'}<br/><Said text={text}/></p>
    {command && !readOnly && <p>Next · <Command text={command} powershell={powershell}/></p>}
    <p className="dim">Last activity · {plan.last_activity ? <><Value of={plan.last_activity.at} format={when}/> · <Value of={plan.last_activity.record}/></> : 'none yet'}</p></>
}

// Beside the state, and never as the state: whether a process of this very server runs the plan now, or how its last one ended.
export function Process({read}:{read:ReturnType<typeof useLive>}) {
  if (readOnly) return null
  if (!read) return <p role="status">Asking whether this server runs the plan…</p>
  if ('problem' in read) return <p className="dim">Whether this server runs the plan is not available: <Said text={read.problem}/></p>
  const of = read.live.process
  if (!of) return <p role="status" className="dim">This server runs no process for the plan.</p>
  return <p role="status" aria-live="polite">{of.running ? <><span className="ok">●</span> A process of this server runs the plan now</> : 'The last process of this server for the plan is over'}
    {' '}· started <Value of={of.started} format={when}/>{of.ended && <> · ended <Value of={of.ended} format={when}/></>} · last record <Value of={of.last_record?.id ?? null}/>
    {of.stopped_by && <><br/><Said text={of.stopped_by}/></>}
    {of.error && <><br/><span className="blocked">■ {of.error.code} · <Said text={of.error.text}/></span></>}</p>
}

// The team the rules chose for the plan, each role with the reason (RC-016): shown, never configured here.
export function Team({team}:{team:Plan['team']}) {
  return <table><thead><tr><th scope="col">Role</th><th scope="col">Specialisation</th><th scope="col">Selected because</th><th scope="col">Runs in the factory</th></tr></thead>
    <tbody>{team.map(role => <tr key={role.role + (role.specialisation ?? '')}>
      <td>{role.name}</td><td>{role.specialisation ?? '–'}</td><td>{role.reason}</td><td>{role.built ? 'built' : 'not built yet'}</td>
    </tr>)}</tbody></table>
}

// The chain of attempts of one task: each run, the run it followed, how it ended, its reviews and the approval of its change.
function Attempts({attempts}:{attempts:Attempt[]}) {
  if (!attempts.length) return <p>Not started yet.</p>
  return <table><thead><tr>{['Attempt','Run','After','Outcome','Verification','Reviews','Approval','Signed by'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{attempts.map(attempt => <tr key={attempt.run}>
      <td>{attempt.attempt}</td><td><Value of={attempt.run}/></td><td><Value of={attempt.after ?? null}/></td>
      <td>{attempt.outcome}</td><td>{attempt.verification ?? '–'}</td><td>{reviewsText(attempt)}</td>
      <td><Value of={attempt.approval ?? null}/></td><td>{attempt.approval ? <SignerMark of={signerOf(attempt)}/> : '–'}</td>
    </tr>)}</tbody></table>
}

export function Findings({attempts}:{attempts:Attempt[]}) {
  const findings = attempts.flatMap(attempt => attempt.reviews.flatMap(review => review.findings.map(finding => ({...finding, run:attempt.run, role:review.role}))))
  if (!findings.length) return null
  return <ul>{findings.map((finding, index) => <li key={index}>
    <code>{finding.run}</code> · {finding.role} · {finding.severity} · <code>{finding.path}</code> · {finding.text}</li>)}</ul>
}

function PlanCard({plan,plans,project,query,session}:{plan:Plan, plans:Loaded<unknown>, project:string, query:string, session?:Session}) {
  const ids = {project, plan:plan.plan}
  const read = useLive(plan.plan,query)
  const blocked = blockedBy(plan, !!(read && 'live' in read && read.live.process?.running))
  const facts:[string,ReactNode][] = [['Plan', <Value of={plan.plan}/>], ['Goal', plan.goal], ['Budget', <Value of={plan.budget.minutes + ' minutes' + (plan.budget.cost_usd === null ? '' : ' · ' + usd(plan.budget.cost_usd) + ' USD')}/>],
    ['Budget basis', plan.budget.basis], ['Used', <Value of={budgetText(plan)}/>], ['Tasks', <Value of={plan.tasks.map(task => task.id).join(', ')}/>], ['Approval', <Value of={plan.approval}/>]]
  return <article>
    <h3><a href={link({screen:'plans', project, plan:plan.plan, query})}><code>{plan.plan}</code></a></h3>
    <p><b>{plan.goal}</b></p>
    <State plan={plan}/>
    <LastStop of={plan.last_stop}/>
    <p>Approval · <Value of={plan.approval}/><br/>Runs · {plan.used.runs} · role runs {plan.used.role_runs} · attempts allowed per task {plan.attempts_max}</p>
    <Budget of={plan}/>
    <Process read={read}/>
    <div className="controls">
      <ActOnStates op="approvePlan" read={plans} ids={ids} facts={facts} session={session} blocked={blocked.approvePlan}/>
      {(['startPlan','pausePlan','resumePlan'] as const).map(op =>
        <Act key={op} op={op} ids={ids} facts={facts} session={op === 'startPlan' ? undefined : session} blocked={blocked[op]}/>)}
    </div>
    <h4>Team</h4>
    <Team team={plan.team}/>
    {plan.tasks.map(task => <details key={task.id}>
      <summary>{task.id} · {task.purpose} · {task.status} · {task.phase ?? 'not started'} · attempts {task.attempts} of {plan.attempts_max}
        {task.open_blocker && <> · blocker {task.open_blocker}</>}{task.waits_for && <> · waits</>}</summary>
      {task.waits_for && <p>Waits for {task.waits_for}</p>}
      {task.after.length > 0 && <p>After {task.after.join(', ')}</p>}
      <Attempts attempts={task.runs}/>
      <Findings attempts={task.runs}/>
    </details>)}
    <h4>Approved by the plan{!readOnly && ', read it'}</h4>
    <Audit rows={plan.approved_by_plan}/>
  </article>
}

// What the plans approved by themselves (grade 1): an audit list, read after the decisions (IR-032).
export function Audit({rows}:{rows:Plan['approved_by_plan']}) {
  if (!rows.length) return <p>The plan approved nothing by itself yet.</p>
  return <ul>{rows.map(row => <li key={row.approval}>
    <code>{when(row.created)}</code> · {row.task} · <code>{row.run}</code> · <code>{row.approval}</code> <SignerMark of="plan"/></li>)}</ul>
}

// All plans of a project, or the one its address names; `audit`: only what they approved by themselves.
export function Plans({id,query,audit,plan:chosen}:{id:string, query:string, audit?:boolean, plan?:string}) {
  const loaded = useResource('plans', 'projects/' + encodeURIComponent(id) + '/plans' + query)
  const session = useSession(id,query)
  return <Card title={audit ? 'Approved by the plans of ' + id + (readOnly ? '' : ', read it') : 'Plans of ' + id}>
    <Resource of={loaded} title={'Plans of ' + id}>{data => audit ? <Audit rows={data.plans.flatMap(plan => plan.approved_by_plan)}/> : <>
      {chosen && <p><a href={link({screen:'plans', project:id, query})}>← All plans of {id}</a></p>}
      {data.plans.filter(plan => !chosen || plan.plan === chosen).map(plan => <PlanCard key={plan.plan} plan={plan} plans={loaded} project={id} query={query} session={ready(session)}/>)}
      {!data.plans.length && <p className="dim">No plan yet. A plan appears here once it is on the default branch and approved.</p>}
    </>}</Resource>
  </Card>
}

