// Data access: every answer of the server, or of the public snapshot, comes through here. Nothing here decides anything.
import {QueryClient,useQuery} from '@tanstack/react-query'
import type {Envelope} from '../generated/envelope'
import type {Overview} from '../generated/overview'
import type {Inbox} from '../generated/inbox'
import type {Portfolio} from '../generated/portfolio'
import type {Workflow} from '../generated/workflow'
import type {Session} from '../generated/session'
import type {Plans} from '../generated/plans'
import type {Project} from '../generated/project'
import type {Projects} from '../generated/projects'
import type {Lifecycle} from '../generated/lifecycle'
import type {Chain} from '../generated/chain'
import type {PlanLive} from '../generated/plan-live'
import type {Proposals} from '../generated/proposals'
import type {Ask} from '../generated/ask'
import type {Job} from '../generated/job'
import type {Memory} from '../generated/memory'
import type {Conversation} from '../generated/conversation'
import type {Network} from '../generated/network'
import type {NetworkNode} from '../generated/network-node'
import type {Settings} from '../generated/settings'
import type {AgentRegistry} from '../generated/agent-registry'
import type {Draft,DraftList} from './drafts'

type Resources = {overview:Overview, inbox:Inbox, portfolio:Portfolio, workflow:Workflow, session:Session, plans:Plans,
  project:Project, projects:Projects, 'plan-live':PlanLive, proposals:Proposals, ask:Ask, drafts:DraftList, draft:Draft, lifecycle:Lifecycle, chain:Chain,
  memory:Memory, conversation:Conversation, network:Network, 'network-node':NetworkNode, settings:Settings, 'agent-registry':AgentRegistry}
type Snapshot = Record<string,Envelope>
declare global { interface Window { FACTORY_READ_ONLY?:unknown, FACTORY_DATA?:Snapshot } }

// The public export (FR-166, FR-194) sets FACTORY_READ_ONLY before this script runs: read once, no token, no stream, no write.
export const readOnly = typeof window !== 'undefined' && window.FACTORY_READ_ONLY === true
export const NOT_IN_SNAPSHOT = 'not in this snapshot'
// A server of one project has no portfolio, and says so in the page it serves: it is not asked for one (issue #176).
export const oneProject = () => typeof document !== 'undefined' && !!document.querySelector('meta[name=factory-one-project]')
export const JOB_INTERVAL = 2000                             // ms between two looks at a job of the server

export function answered(envelope:Envelope) {
  return envelope.outcome === 'done' || envelope.outcome === 'nothing_to_do'
}

// `path` is the part after /v0/, with the mock's ?case= where there is one; the snapshot is keyed without it.
export async function fetchEnvelope(path:string, signal?:AbortSignal):Promise<Envelope> {
  if (readOnly) {
    const held = window.FACTORY_DATA?.[path.split('?')[0]]
    return held ?? {schema:'factory/command-center/0', resource:'', outcome:'usage', data:{}, next:null, derived:{source:'export'},
      error:{code:'not_in_the_snapshot', text:NOT_IN_SNAPSHOT}}
  }
  const response = await fetch('/v0/' + path, {signal, headers:{Accept:'application/json'}})
  return response.json()
}

// `late`: why the data could not be read again; what is shown is what the server said before.
export type Loaded<T> = {state:'loading'} | {state:'ready', data:T, derived:Envelope['derived'], late?:string} | {state:'missing'} | {state:'absent'} |
  {state:'error', text:string, next:Envelope['next']}

const PASSES = ['environment','platform','interrupted']      // outcomes that say nothing against what was shown before

// The cache of the page (ADR-0028). Only the page says when it is read again: at an event of the server, after a write, on Refresh
// and when a screen opens; a part that is drawn within FRESH of the answer takes it. It asks this machine, so it asks also while
// the browser calls itself offline.
const FRESH = 1000                                           // ms
export const newCache = () => new QueryClient({defaultOptions:{queries:{staleTime:FRESH, retry:false, networkMode:'always', refetchOnWindowFocus:false, refetchOnReconnect:false}}})

class NotRead extends Error { constructor(text:string, readonly next:Envelope['next']) { super(text) } }

// One answer as a state. It throws where the answer says nothing against what was shown before: the cache then keeps that.
async function read<K extends keyof Resources>(resource:K, path:string, signal:AbortSignal):Promise<Loaded<Resources[K]>> {
  const envelope = await fetchEnvelope(path,signal)
  if (answered(envelope) && envelope.resource === resource) return {state:'ready', data:envelope.data as unknown as Resources[K], derived:envelope.derived}
  if (envelope.error?.code === 'not_in_the_snapshot') return {state:'missing'}
  if (envelope.error?.code === 'route_unknown') return {state:'absent'}
  const text = envelope.error?.text ?? 'the server gave no reason'
  if (PASSES.includes(envelope.outcome)) throw new NotRead(text,envelope.next)
  return {state:'error', text, next:envelope.next}
}

// Why nothing was read: what the core said, or that nobody answered (FR-161: with the core stopped, "Unavailable" and never a zero).
const failure = (error:Error) => error instanceof NotRead ? {text:error.message, next:error.next} :
  {text:'the local server does not answer (' + error.message + ')', next:null}

// One resource of the contract; what was read stays until the new answer is there, so that a refresh closes nothing and loses
// no typed text (issue #149). Without a path nothing is read (`absent`). A snapshot without it gives `missing` (FR-194); a server
// without its route (404 route_unknown, as before the drafts of C.1e) gives `absent`.
export function useResource<K extends keyof Resources>(resource:K, path:string|undefined):Loaded<Resources[K]> {
  const {data,error} = useQuery({queryKey:[resource,path], queryFn:({signal}) => read(resource,path!,signal), enabled:path !== undefined})
  if (path === undefined) return {state:'absent'}
  if (!error) return data ?? {state:'loading'}
  return data?.state === 'ready' ? {...data, late:failure(error).text} : {state:'error', ...failure(error)}
}

export function watch(refresh:() => void, connection:(message:string) => void) {
  const stream = new EventSource('/v0/events')
  let lost = false
  stream.onmessage = refresh
  stream.onerror = () => { lost = true; connection('Disconnected · retrying') }
  stream.onopen = () => {
    connection('Connected')
    if (lost) refresh()
    lost = false
  }
  return () => stream.close()
}

// The writes (IR-028, IR-035): the identifiers in the path, a typed field in the body, the token of this page in a header.
export type Started = {job:string, resource:string}
export type Followed = Pick<Job,'state'|'answer'> & Partial<Job>    // a job the server refused to show has only its state and the refusal

function token() {
  return document.querySelector<HTMLMetaElement>('meta[name=factory-token]')?.content ?? ''
}

export async function post(path:string, body?:Record<string,string>):Promise<Envelope|Started> {
  const headers:Record<string,string> = {'X-Factory-Token':token(), Accept:'application/json'}
  if (body) headers['Content-Type'] = 'application/json'
  const response = await fetch('/v0/' + path, {method:'POST', headers, body:body && JSON.stringify(body)})
  return response.json()
}

export function isStarted(answer:Envelope|Started):answer is Started {
  return 'job' in answer && !('outcome' in answer)
}

// A job of the server (a long operation): looked at every JOB_INTERVAL until it ended. Returns what stops the looking.
export function followJob(resource:string, onState:(job:Followed) => void) {
  let timer:ReturnType<typeof setTimeout>|undefined, stopped = false
  const look = async () => {
    const envelope = await fetchEnvelope(resource.replace(/^\/v0\//,'')).catch(() => undefined)
    if (stopped) return
    if (!envelope) { timer = setTimeout(look,JOB_INTERVAL); return }        // no answer says nothing of the job: ask again
    const job = envelope.data as unknown as Job
    onState(answered(envelope) ? job : {state:'failed', answer:envelope})
    if (answered(envelope) && job.state === 'running') timer = setTimeout(look,JOB_INTERVAL)
  }
  look()
  return () => { stopped = true; clearTimeout(timer) }
}
