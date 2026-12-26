// The decision on the change of a run and its merge, side by side (FR-174; issue #150, W9): every screen that offers one
// offers the other, from here. What applies now is what the inbox of the core says waits for the run; the other control is
// disabled with its reason. Approve and merge stay two operations, each with its own dialog.
import type {ReactNode} from 'react'
import type {Inbox} from '../generated/inbox'
import type {Project} from '../generated/project'
import type {Session} from '../generated/session'
import {Act} from './Act'
import {readOnly,type Loaded} from './data'
import {Value} from './shared'

type Waiting = Inbox['items'][number]
export type RunRow = Project['runs'][number]
type Reasons = {decide?:string, merge?:string}               // why a control does not apply now; absent: it applies

const waitsFor = (inbox:Loaded<Inbox>, run:string, kinds:Waiting['kind'][]) =>
  inbox.state === 'ready' ? inbox.data.items.find(item => item.run === run && kinds.includes(item.kind)) : undefined

function reasonsOf(inbox:Loaded<Inbox>, run:string, row?:RunRow):Reasons {
  const both = (why:string) => ({decide:why, merge:why})
  if (inbox.state === 'loading') return both('reading what waits')
  if (inbox.state !== 'ready') return both('what waits is not available; refresh to retry')
  const waiting = waitsFor(inbox,run,['approve_change','merge'])
  if (waiting) return waiting.kind === 'merge' ? {decide:'the change is approved already'} : {merge:'the change is not approved yet'}
  if (waitsFor(inbox,run,['blocker'])) return both('a blocker of the run waits for a decision first')
  if (row?.rejection && row.rejection !== '-') return both('the change was rejected: ' + row.rejection)
  return both('nothing of this change waits: it is merged or superseded, or its verification has not passed')
}

type Props = {project:string, task:string, run:string, inbox:Loaded<Inbox>, row?:RunRow, session?:Session}

export function ChangeActions({project,task,run,inbox,row,session}:Props) {
  if (readOnly) return null
  const ids = {project,task,run}
  const reasons = reasonsOf(inbox,run,row)
  const waiting = waitsFor(inbox,run,['approve_change','merge'])
  const facts:[string,ReactNode][] = [['Project', <Value of={project}/>], ['Task', <Value of={task}/>], ['Run', <Value of={run}/>],
    ['Head commit', <Value of={row?.head}/>], ['Evidence', <Value of={waiting?.kind === 'approve_change' ? waiting.record : row?.evidence}/>],
    ['Approval', <Value of={waiting?.kind === 'merge' ? waiting.record : row?.approval}/>]]
  const unsigned:[string,ReactNode][] = [['Session', <Value of={session?.open ? session.session : null}/>],
    ['Policy clause', 'none: a merge signs nothing, it needs the approval of the change']]
  return <>
    <Act op="approveChange" ids={ids} facts={facts} session={session} blocked={reasons.decide}/>
    <Act op="rejectChange" ids={ids} facts={facts} session={session} blocked={reasons.decide}/>
    <Act op="mergeChange" ids={ids} facts={[...facts, ...unsigned]} blocked={reasons.merge}/>
  </>
}
