// The control of one write: absent in the public snapshot (FR-166), disabled with its reason while it does not apply
// (`blocked`) or while a job of the server works on the same (`job`, issue #149), disabled with the command for the terminal
// while no session is open and the operation needs one (FR-192), else a button that opens the dialog of Confirm (FR-174).
import {useId,type ReactNode} from 'react'
import type {Envelope} from '../generated/envelope'
import {OPEN_SESSION,operations,type Ids,type Op} from './actions'
import {Availability} from './Availability'
import {readOnly,type Loaded} from './data'
import {useDialog} from './Dialogs'
import {blockedBy,type ServerJob} from './Run'
import type {Session} from '../generated/session'
import {Command,Value,useRefresh,when} from './shared'

// `text`: the typed field when the page composed it (the answers of F2); the dialog then shows it instead of asking for it.
// `label`: the words of the button where they are not those of the operation.
type Props = {op:Op, label?:string, ids:Ids, facts?:[string,ReactNode][], session?:Session, text?:string, blocked?:string, job?:ServerJob, onAnswer?:(answer:Envelope) => void,
  answer?:(answer:Envelope) => ReactNode}

// The approval of states on the default branch: it names the commit they were `read` at, and the core refuses if one moved since (SR-059).
export function ActOnStates({read,...props}:Props & {read:Loaded<unknown>}) {
  const head = read.state === 'ready' ? read.derived.commits?.find(commit => commit.project === props.ids.project)?.default ?? undefined : undefined
  return <Act {...props} ids={{...props.ids, head}} facts={[...props.facts ?? [], ['Read at the commit', <Value of={head}/>]]}
    blocked={props.blocked ?? (head ? undefined : 'the commit of the default branch is not known yet')}/>
}

export function Act({op,label = operations[op].label,ids,facts = [],session,text,blocked,job,onAnswer,answer}:Props) {
  const reason = useId()
  const refresh = useRefresh()
  const operation = operations[op]
  const why = blockedBy(job,op) ?? blocked
  const closed = operation.owner && !session?.open
  const signed:[string,ReactNode][] = session && (operation.owner || operation.kinds && session.open) ? [   // a pause needs no session, but an open one counts it
    ['Session', <Value of={session.session}/>], ['Valid until', <Value of={session.valid_until} format={when}/>],
    ['Policy', <Value of={session.policy?.hash}/>],
    ['Policy clause', operation.kinds?.length ? <Value of={'approves ' + session.approves.join(', ')}/> : '–']
  ] : []
  const open = useDialog({op, ids, facts:[...facts, ...signed], text, answer, inSession:session?.open, blocked:why ?? (closed ? 'no session is open any more' : undefined),
    onAnswer:answer => { onAnswer?.(answer); refresh() }})
  if (readOnly) return null
  if (why) return <span className="held">
    <button type="button" disabled aria-describedby={reason}>{label}</button><span className="dim" id={reason}>{why}</span></span>
  if (closed) return <Availability state="restricted" text="an open session" action={label}>
    <span className="dim">{!session && 'session not available · '}start the server with a session, or act in the terminal
      <span className="commands"><Command text={OPEN_SESSION}/><Command text={operation.command(ids)}/></span></span></Availability>
  return <button type="button" onClick={open}>{label}</button>
}
