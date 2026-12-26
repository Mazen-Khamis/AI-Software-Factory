// A draft that is a plan of several tasks (FR-181; issue #150, W12): what the owner approves with it, and the approval in
// one confirmed click. Shown as the core reads it from the draft branch; the core checks the policy and refuses outside it.
import type {ReactNode} from 'react'
import type {Session} from '../generated/session'
import {Act} from './Act'
import type {DraftPlan} from './drafts'
import {Team} from './Plans'
import type {ServerJob} from './Run'
import {Facts,Value,usd} from './shared'

type Props = {project:string, task:string, head:string, plan:DraftPlan, facts:[string,ReactNode][], job?:ServerJob, session?:Session}

export function PlanDraft({plan}:{plan:DraftPlan}) {
  return <>
    <p>This draft is the plan <Value of={plan.plan}/>: one approval covers the plan and every task of it.</p>
    <Facts rows={summary(plan)}/>
    <table><thead><tr>{['Task','Purpose','After','May change'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{plan.tasks.map(task => <tr key={task.id}><td><Value of={task.id}/></td><td>{task.purpose}</td>
        <td><Value of={task.after.join(', ') || null}/></td><td><Value of={task.allowed_paths.join(', ')}/></td></tr>)}</tbody></table>
    <h4>Team</h4>
    <Team team={plan.team}/>
  </>
}

export function ApprovePlanDraft({project,task,head,plan,facts,job,session}:Props) {
  const covered = session?.policy?.plans
  return <Act op="approvePlanDraft" ids={{project, task, head, plan:plan.plan}} job={job} session={session} facts={[...facts, ['Plan', <Value of={plan.plan}/>],
    ...summary(plan), ['Tasks', <Value of={plan.tasks.map(entry => entry.id).join(', ')}/>],
    ['Team', plan.team.map(role => role.name).join(', ')],
    ['Plans the policy covers', <Value of={Array.isArray(covered) ? covered.join(', ') || 'none' : covered}/>]]}/>
}

function summary(plan:DraftPlan):[string,ReactNode][] {
  const cost = plan.budget.cost_usd === null ? 'cost not estimable' : usd(plan.budget.cost_usd) + ' USD'
  return [['Goal', plan.goal], ['Budget', <Value of={plan.budget.minutes + ' minutes · ' + cost}/>], ['Budget basis', plan.budget.basis],
    ['Attempts per task', <Value of={plan.attempts_max}/>]]
}
