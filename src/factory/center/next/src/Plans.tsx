// Plans (F3; IR-032, RC-016, RC-019, FR-191): per project each plan with its team, its tasks, the chain of attempts and the
// budget used against the budget; its live state from the server, read every few seconds; start, pause with a reason,
// resume and approve as writes of IR-035. Read from the core, decided nowhere here.
import type {ReactNode} from 'react'
import {useEffect,useState} from 'react'
import type {Plans as PlansData} from '../generated/plans'
import type {PlanLive} from '../generated/plan-live'
import {Act} from './Act'
import {answered,fetchEnvelope,readOnly,useResource} from './data'
import type {Session} from '../generated/session'
import {useSession} from './Session'
import {Facts,Resource,Value,ready,usd,when} from './shared'

type Plan = PlansData['plans'][number]
type Attempt = Plan['tasks'][number]['runs'][number]
export const LIVE_INTERVAL = 3000                            // ms between two reads of the live state of a plan

function budgetText(plan:Plan) {
  const cost = plan.used.cost_usd !== null && plan.budget.cost_usd !== null ? ' · ' + usd(plan.used.cost_usd) + ' of ' + usd(plan.budget.cost_usd) + ' USD' : ''
  return plan.used.minutes + ' of ' + plan.budget.minutes + ' minutes' + cost + ' · ' + plan.used.runs + ' runs · ' + plan.used.role_runs + ' role runs'
}

function stateText(plan:Plan) {
  if (plan.paused) return plan.paused_by_control ? 'Paused by ' + plan.paused_by_control : 'Paused · ' + (plan.over_budget ?? 'budget exceeded')
  if (plan.over_budget) return 'Over budget · ' + plan.over_budget
  return plan.approval ? 'Approved · ' + plan.approval : 'Not approved'
}

function gradeText(attempt:Attempt) {
  if (attempt.grade) return 'grade ' + attempt.grade + ' · signed by the core in a session'
  return attempt.approval ? 'grade 2 · signed by the human' : '–'
}

function reviewsText(attempt:Attempt) {
  if (!attempt.reviews.length) return '–'
  return attempt.reviews.map(review => review.role + ': ' + review.verdict + ' · ' + review.findings.length + ' finding(s) · ' + review.model).join('; ')
}

// The live state of a plan the server runs (FR-191): read again every LIVE_INTERVAL; the snapshot is read once.
export function useLive(plan:string, query:string) {
  const [live,set] = useState<{live:PlanLive}|{problem:string}>()
  useEffect(() => {
    let timer:ReturnType<typeof setTimeout>|undefined, stopped = false
    const look = async () => {
      const envelope = await fetchEnvelope('plans/' + plan + '/live' + query)
      if (stopped) return
      set(answered(envelope) ? {live:envelope.data as unknown as PlanLive} : {problem:envelope.error?.text ?? 'not answered'})
      if (!readOnly) timer = setTimeout(look,LIVE_INTERVAL)
    }
    look()
    return () => { stopped = true; clearTimeout(timer) }
  },[plan,query])
  return live
}

function Live({plan,query}:{plan:string, query:string}) {
  const read = useLive(plan,query)
  if (!read) return <p role="status">Reading the live state…</p>
  if ('problem' in read) return <p className="dim">Live state not available: {read.problem}</p>
  const live = read.live
  return <p role="status" aria-live="polite">Live · <strong className={live.state}>{live.state.replace('_',' ')}</strong> · started <Value of={live.started} format={when}/>
    {live.ended && <> · ended <Value of={live.ended} format={when}/></>} · last record <Value of={live.last_record?.id ?? null}/>
    {live.stopped_by && !readOnly && <><br/>{live.stopped_by}</>}
    {live.error && !readOnly && <><br/><span className="blocked">■ {live.error.code} · {live.error.text}</span></>}</p>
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
  return <table><thead><tr>{['Attempt','Run','After','Outcome','Verification','Reviews','Approval','Grade'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{attempts.map(attempt => <tr key={attempt.run}>
      <td>{attempt.attempt}</td><td><Value of={attempt.run}/></td><td><Value of={attempt.after ?? null}/></td>
      <td>{attempt.outcome}</td><td>{attempt.verification ?? '–'}</td><td>{reviewsText(attempt)}</td>
      <td><Value of={attempt.approval ?? null}/></td><td>{gradeText(attempt)}</td>
    </tr>)}</tbody></table>
}

function Findings({attempts}:{attempts:Attempt[]}) {
  const findings = attempts.flatMap(attempt => attempt.reviews.flatMap(review => review.findings.map(finding => ({...finding, run:attempt.run, role:review.role}))))
  if (!findings.length) return null
  return <ul>{findings.map((finding, index) => <li key={index}>
    <code>{finding.run}</code> · {finding.role} · {finding.severity} · <code>{finding.path}</code> · {finding.text}</li>)}</ul>
}

function PlanCard({plan,project,query,session}:{plan:Plan, project:string, query:string, session?:Session}) {
  const ids = {project, plan:plan.plan}
  const facts:[string,ReactNode][] = [['Plan', <Value of={plan.plan}/>], ['Goal', plan.goal], ['Budget', <Value of={plan.budget.minutes + ' minutes' + (plan.budget.cost_usd === null ? '' : ' · ' + usd(plan.budget.cost_usd) + ' USD')}/>],
    ['Budget basis', plan.budget.basis], ['Used', <Value of={budgetText(plan)}/>], ['Tasks', <Value of={plan.tasks.map(task => task.id).join(', ')}/>], ['Approval', <Value of={plan.approval}/>]]
  return <article>
    <h3><code>{plan.plan}</code></h3>
    <p><b>{plan.goal}</b></p>
    <p>{stateText(plan)}<br/>Budget used · {budgetText(plan)}<br/>Attempts allowed per task · {plan.attempts_max}</p>
    <Live plan={plan.plan} query={query}/>
    <div className="controls">
      <Act op="approvePlan" ids={ids} facts={facts} session={session}/>
      <Act op="startPlan" ids={ids} facts={facts}/>
      <Act op="pausePlan" ids={ids} facts={facts} session={session}/>
      <Act op="resumePlan" ids={ids} facts={facts} session={session}/>
    </div>
    <h4>Team</h4>
    <Team team={plan.team}/>
    {plan.tasks.map(task => <details key={task.id}>
      <summary>{task.id} · {task.purpose} · {task.status} · {task.phase ?? 'not started'} · attempts {task.attempts} of {plan.attempts_max}
        {task.open_blocker && <> · blocker {task.open_blocker}</>}</summary>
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
    <code>{row.created}</code> · {row.task} · <code>{row.run}</code> · <code>{row.approval}</code></li>)}</ul>
}

export function Plans({id,query,revision,audit}:{id:string, query:string, revision:number, audit?:boolean}) {
  const loaded = useResource('plans', 'projects/' + encodeURIComponent(id) + '/plans' + query, revision)
  const session = useSession(id,query,revision)
  return <section><h2>{audit ? 'Approved by the plans of ' + id + (readOnly ? '' : ', read it') : 'Plans of ' + id}</h2>
    <Resource of={loaded} title={'Plans of ' + id}>{data => audit ? <Audit rows={data.plans.flatMap(plan => plan.approved_by_plan)}/> : <>
      {data.plans.map(plan => <PlanCard key={plan.plan} plan={plan} project={id} query={query} session={ready(session)}/>)}
      {!data.plans.length && <p className="dim">No plan yet. A plan appears here once it is on the default branch and approved.</p>}
    </>}</Resource>
  </section>
}

