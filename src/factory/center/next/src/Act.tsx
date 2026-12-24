// The control of one write: absent in the public snapshot (FR-166), disabled with the command for the terminal while no
// session is open and the operation needs one (FR-192), else a button that opens the dialog of Confirm (FR-174).
import {useState,type ReactNode} from 'react'
import type {Envelope} from '../generated/envelope'
import {OPEN_SESSION,operations,type Ids,type Op} from './actions'
import {Confirm} from './Confirm'
import {readOnly} from './data'
import type {SessionData} from './Session'
import {Command,Value,useRefresh,when} from './shared'

type Props = {op:Op, ids:Ids, facts?:[string,ReactNode][], session?:SessionData, onAnswer?:(answer:Envelope) => void}

export function Act({op,ids,facts = [],session,onAnswer}:Props) {
  const [open,show] = useState(false)
  const refresh = useRefresh()
  if (readOnly) return null
  const operation = operations[op]
  if (operation.owner && !session?.open) return <span className="no-session">
    <button type="button" disabled>{operation.label}</button>
    <span className="dim"> {session ? 'no session' : 'session not available'} · start <Command text={OPEN_SESSION}/> or
      run <Command text={operation.command(ids)}/></span></span>
  const signed:[string,ReactNode][] = operation.owner && session ? [
    ['Session', <Value of={session.session}/>], ['Valid until (UTC)', <Value of={session.valid_until} format={when}/>],
    ['Policy', <Value of={session.policy?.hash}/>],
    ['Policy clause', operation.kind ? <Value of={'approves ' + (session.approves ?? session.policy?.approves)?.join(', ')}/> : '–']
  ] : []
  return <>
    <button type="button" onClick={() => show(true)}>{operation.label}</button>
    {open && <Confirm op={op} ids={ids} facts={[...facts, ...signed]} onClose={answer => {
      show(false)
      if (answer) { onAnswer?.(answer); refresh() }
    }}/>}
  </>
}
