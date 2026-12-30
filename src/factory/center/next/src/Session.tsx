// The session of a project (F1; ADR-0022, SR-056): open or not, its time and count, and the scope of its policy.
import type {Session} from '../generated/session'
import {Act} from './Act'
import {Availability} from './Availability'
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {OPEN_SESSION} from './actions'
import {Command,Facts,Resource,Value,when} from './shared'

export function useSession(project:string, query:string) {
  return useResource('session', 'projects/' + encodeURIComponent(project) + '/session' + query)
}

// The scope of the session (SR-056). The projects and the budget per plan are read at the top, where the server copies
// them from the policy: null there is a policy of before ADR-0022 that does not state them, absent is "not available".
function scope(session:Session) {
  const policy = session.policy
  const list = (value:unknown) => value == null ? undefined : value === 'all' ? 'all' : Array.isArray(value) ? value.join(', ') || 'none' : value
  return {
    approves: list(session.approves), projects: session.projects === null ? null : list(session.projects), plans: list(policy?.plans ?? session.plans),
    budget: session.budget_per_plan_usd, hours: session.max_hours ?? policy?.max_hours,
    approvals: session.max_approvals ?? policy?.max_approvals
  }
}

export function SessionPanel({project,query}:{project:string, query:string}) {
  const loaded = useSession(project,query)
  return <Card title={'Session of ' + project}>
    <Resource of={loaded} title="Session">{session => <SessionFacts project={project} session={session}/>}</Resource>
  </Card>
}

// The session of a project in one line, for a list of projects; opened, it shows the scope or how to open one (FR-190).
export function SessionLine({project,query}:{project:string, query:string}) {
  const loaded = useSession(project,query)
  return <Resource of={loaded} title="Session">{session => <details>
    <summary>{session.open ? <>◐ Session until <Value of={session.valid_until} format={when}/></> : '◇ No open session'}</summary>
    <SessionFacts project={project} session={session}/></details>}</Resource>
}

export function SessionFacts({project,session}:{project:string, session:Session}) {
  if (!session.open && readOnly) return <p className="dim">◇ This snapshot shows no session.</p>
  if (!session.open) return <article><p>◇ No session · <Availability state="restricted" text="an open session"/> · to act from this page start the server with a session
    in your terminal: <Command text={OPEN_SESSION}/></p>
    {session.ended.length > 0 && <p className="dim">Ended · {session.ended.join(', ')}</p>}</article>
  const of = scope(session)
  return <article>
    {!readOnly && <Availability state="available" text="the session signs what its policy lists"/>}
    <Facts rows={[
      ['Session', <Value of={session.session}/>], ['Valid until', <Value of={session.valid_until} format={when}/>],
      ['Count used / max', session.count ? <Value of={session.count.used + ' / ' + session.count.max}/> : <>left <Value of={session.approvals_left}/></>],
      ['Approves', <Value of={of.approves}/>], ['Projects', <Stated of={of.projects}/>], ['Plans', <Value of={of.plans}/>],
      ['Budget per plan (USD)', <Stated of={of.budget}/>], ['Hours at most', <Value of={of.hours}/>], ['Approvals at most', <Value of={of.approvals}/>],
      ['Policy', <Value of={session.policy?.hash}/>]
    ]}/>
    <Act op="closeSession" ids={{project}} session={session}/>
  </article>
}

function Stated({of}:{of:unknown}) {
  return of === null ? <span className="dim">not stated</span> : <Value of={of}/>
}
