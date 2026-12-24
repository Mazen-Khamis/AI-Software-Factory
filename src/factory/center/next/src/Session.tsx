// The session of a project (F1; ADR-0022, SR-056): open or not, its time and count, and the scope of its policy.
import type {Session} from '../generated/session'
import {Act} from './Act'
import {useResource} from './data'
import {OPEN_SESSION} from './actions'
import {Command,Facts,Resource,Value,when} from './shared'

// The fields of the resource after C.1d (package 2) beside those of schemas/session.schema.json; a scope not yet delivered at
// the top is read from the policy, which the core delivers today, and else shown as not available.
export type SessionData = Session & {count?:{used:number, max:number}, approves?:string[], projects?:string[],
  budget_per_plan_usd?:number|null, max_hours?:number|null, max_approvals?:number|null}

export function useSession(project:string, query:string, revision:number) {
  return useResource('session', 'projects/' + encodeURIComponent(project) + '/session' + query, revision)
}

function scope(session:SessionData) {
  const policy = session.policy
  const list = (value:unknown) => value === undefined ? undefined : value === 'all' ? 'all' : Array.isArray(value) ? value.join(', ') || 'none' : value
  return {
    approves: list(session.approves ?? policy?.approves), projects: list(session.projects ?? policy?.projects),
    plans: list(policy?.plans ?? session.plans), budget: session.budget_per_plan_usd ?? policy?.budget_per_plan_usd,
    hours: session.max_hours ?? policy?.max_hours, approvals: session.max_approvals ?? policy?.max_approvals
  }
}

export function SessionPanel({project,query,revision}:{project:string, query:string, revision:number}) {
  const loaded = useSession(project,query,revision)
  return <section><h2>Session of {project}</h2>
    <Resource of={loaded} title="Session">{session => <SessionFacts project={project} session={session}/>}</Resource>
  </section>
}

export function SessionFacts({project,session}:{project:string, session:SessionData}) {
  if (!session.open) return <article><p><strong className="dim">◇ No session</strong> · to act from this page start the server with a session
    in your terminal: <Command text={OPEN_SESSION}/></p>
    {session.ended.length > 0 && <p className="dim">Ended · {session.ended.join(', ')}</p>}</article>
  const of = scope(session)
  return <article>
    <Facts rows={[
      ['Session', <Value of={session.session}/>], ['Valid until (UTC)', <Value of={session.valid_until} format={when}/>],
      ['Count used / max', session.count ? <Value of={session.count.used + ' / ' + session.count.max}/> : <>left <Value of={session.approvals_left}/></>],
      ['Approves', <Value of={of.approves}/>], ['Projects', <Value of={of.projects}/>], ['Plans', <Value of={of.plans}/>],
      ['Budget per plan (USD)', <Value of={of.budget}/>], ['Hours at most', <Value of={of.hours}/>], ['Approvals at most', <Value of={of.approvals}/>],
      ['Policy', <Value of={session.policy?.hash}/>]
    ]}/>
    <Act op="closeSession" ids={{project}} session={session}/>
  </article>
}
