import type {Envelope} from '../generated/envelope'
import type {Overview} from '../generated/overview'
import type {Inbox} from '../generated/inbox'
import type {Portfolio} from '../generated/portfolio'
import type {Workflow} from '../generated/workflow'
import type {Session} from '../generated/session'
import type {Plans} from '../generated/plans'
import type {Proposals} from '../generated/proposals'
import type {Ask} from '../generated/ask'
import type {Decision} from '../generated/decision'

type Resources = {overview: Overview, inbox: Inbox, portfolio: Portfolio, workflow: Workflow,
  session: Session, plans: Plans, proposals: Proposals, ask: Ask, decision: Decision}

export async function request<K extends keyof Resources>(resource: K, path: string, options?: RequestInit) {
  const response = await fetch('/v0/' + path, options)
  const result: Envelope = await response.json()
  const answered = result.outcome === 'done' || result.outcome === 'nothing_to_do'
  if (!answered || !response.ok || result.error || result.resource !== resource)
    throw Error(result.error?.text ?? 'Unexpected response. Refresh the page.')
  return {data: result.data as unknown as Resources[K], derived: result.derived}
}

export async function readFactory(query: string, signal: AbortSignal) {
  const options = {signal, headers:{Accept:'application/json'}}
  const [overview, inbox, portfolio, proposals] = await Promise.allSettled([
    request('overview', 'overview' + query, options),
    request('inbox', 'inbox' + query, options),
    request('portfolio', 'portfolio' + query, options),
    request('proposals', 'proposals' + query, options)
  ])
  if (overview.status === 'rejected' && portfolio.status === 'rejected')
    throw overview.reason
  return {
    overview: overview.status === 'fulfilled' ? overview.value : undefined,
    inbox: inbox.status === 'fulfilled' ? inbox.value.data : undefined,
    portfolio: portfolio.status === 'fulfilled' ? portfolio.value.data : undefined,
    proposals: proposals.status === 'fulfilled' ? proposals.value.data : undefined,
    derived: portfolio.status === 'fulfilled' ? portfolio.value.derived :
      overview.status === 'fulfilled' ? overview.value.derived : undefined
  }
}

export type Picture = Awaited<ReturnType<typeof readFactory>>

export function watch(refresh: () => void, connection: (message:string) => void) {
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
