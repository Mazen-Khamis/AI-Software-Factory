import type {Plans as PlansData} from '../generated/plans'
import {useEffect,useState} from 'react'
import {request} from './data'
import {Command} from './Overview'
import sample from '../../../../../docs/03-architecture/spec/command-center/fixtures/plans.normal.json'

type Plan = PlansData['plans'][number]
type Attempt = Plan['tasks'][number]['runs'][number]
type Finding = Attempt['reviews'][number]['findings'][number] & {run:string, role:string}

function budgetText(plan:Plan) {
  const cost = plan.used.cost_usd !== null && plan.budget.cost_usd !== null ?
    ' · ' + plan.used.cost_usd.toFixed(2) + ' of ' + plan.budget.cost_usd.toFixed(2) + ' USD' : ''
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

// The team the rules chose for the plan, each role with the reason (RC-016): shown, never configured here.
function Team({team}:{team:Plan['team']}) {
  return <table><thead><tr><th>Role</th><th>Specialisation</th><th>Selected because</th><th>Runs in the factory</th></tr></thead>
    <tbody>{team.map(role => <tr key={role.role + (role.specialisation ?? '')}>
      <td>{role.name}</td><td>{role.specialisation ?? '–'}</td><td>{role.reason}</td><td>{role.built ? 'built' : 'not built yet'}</td>
    </tr>)}</tbody></table>
}

// The chain of attempts of one task: each run, the run it followed, how it ended, its reviews and the approval of its change.
function Attempts({attempts}:{attempts:Attempt[]}) {
  if (!attempts.length) return <p>Not started yet.</p>
  return <table><thead><tr><th>Attempt</th><th>Run</th><th>After</th><th>Outcome</th><th>Verification</th><th>Reviews</th><th>Approval</th><th>Grade</th></tr></thead>
    <tbody>{attempts.map(attempt => <tr key={attempt.run}>
      <td>{attempt.attempt}</td><td><code>{attempt.run}</code></td><td><code>{attempt.after ?? '–'}</code></td>
      <td>{attempt.outcome}</td><td>{attempt.verification ?? '–'}</td><td>{reviewsText(attempt)}</td>
      <td><code>{attempt.approval ?? '–'}</code></td><td>{gradeText(attempt)}</td>
    </tr>)}</tbody></table>
}

// Every finding of the reviews of a task, with the run and the role it comes from; nothing when there is none.
function Findings({attempts}:{attempts:Attempt[]}) {
  const findings:Finding[] = attempts.flatMap(attempt => attempt.reviews.flatMap(review =>
    review.findings.map(finding => ({...finding, run:attempt.run, role:review.role}))))
  if (!findings.length) return null
  return <ul>{findings.map((finding, index) => <li key={index}>
    <code>{finding.run}</code> · {finding.role} · {finding.severity} · <code>{finding.path}</code> · {finding.text}</li>)}</ul>
}

function PlanCard({plan}:{plan:Plan}) {
  return <article>
    <h3><code>{plan.plan}</code></h3>
    <p><b>{plan.goal}</b></p>
    <p>{stateText(plan)}<br/>Budget used · {budgetText(plan)}<br/>Attempts allowed per task · {plan.attempts_max}</p>
    <h4>Team</h4>
    <Team team={plan.team}/>
    {plan.tasks.map(task => <details key={task.id}>
      <summary>{task.id} · {task.purpose} · {task.status} · {task.phase ?? 'not started'} · attempts {task.attempts} of {plan.attempts_max}
        {task.open_blocker && <> · blocker {task.open_blocker}</>}</summary>
      {task.after.length > 0 && <p>After {task.after.join(', ')}</p>}
      <Attempts attempts={task.runs}/>
      <Findings attempts={task.runs}/>
    </details>)}
    <h4>Approved by the plan, read it</h4>
    <Audit rows={plan.approved_by_plan}/>
    {plan.commands.pause && plan.commands.resume && <>
      <h4>Pause or resume</h4>
      <p>Prepared as text to copy, not started from here: the recording key signs it in a terminal (IR-028).</p>
      <Command text={plan.commands.pause}/>
      <Command text={plan.commands.resume}/>
    </>}
  </article>
}

// What the plans approved by themselves (grade 1): an audit list, read after the decisions (IR-032).
export function Audit({rows}:{rows:Plan['approved_by_plan']}) {
  if (!rows.length) return <p>The plan approved nothing by itself yet.</p>
  return <ul>{rows.map(row => <li key={row.approval}>
    <code>{row.created}</code> · {row.task} · <code>{row.run}</code> · <code>{row.approval}</code></li>)}</ul>
}

export function Plans({id,preview,query,revision,audit}:{
  id:string, preview:boolean, query:string, revision:number, audit?:boolean
}) {
  const [data,set] = useState<PlansData>()
  const [error,fail] = useState(false)
  useEffect(() => {
    if (preview) {
      if (id === sample.data.project.id) set(sample.data as unknown as PlansData)
      else fail(true)
      return
    }
    const controller = new AbortController()
    request('plans','projects/' + encodeURIComponent(id) + '/plans' + query,{signal:controller.signal})
      .then(result => {set(result.data); fail(false)})
      .catch(() => { if (!controller.signal.aborted) fail(true) })
    return () => controller.abort()
  },[id,preview,query,revision])
  if (error) return <p>{id} · Plans not available. Refresh to retry.</p>
  if (!data) return <p role="status">Loading plans of {id}…</p>
  if (audit) return <section><h2>Approved by the plans of {id}, read it</h2>
    <Audit rows={data.plans.flatMap(plan => plan.approved_by_plan)}/></section>
  return <section><h2>Plans of {id}</h2>
    {data.plans.map(plan => <PlanCard key={plan.plan} plan={plan}/>)}
    {!data.plans.length && <p>No plan yet. A plan appears here once it is on the default branch and approved.</p>}
  </section>
}
