// Whether something can be used, in the four states every screen shares: a word, a shape and a colour, never a colour alone.
// Planned and pending things exist only on the owner's own page, and only while "Show planned" is on: a visitor of the public
// view reads nothing of them (FR-166).
import {createContext,useContext,useId,type ReactNode} from 'react'
import {readOnly} from './data'
import {Mark} from './Mark'

export type State = 'available'|'planned'|'decision'|'restricted'
const MARKS:Record<State,string> = {available:'● Available', planned:'◌ PLANNED', decision:'◆ Pending decision', restricted:'◈ Restricted'}
const MEANS:Record<State,string> = {available:'Works now.', planned:'In the function map, and not built yet.', decision:'Not built before the owner has decided it.',
  restricted:'Built, but one authorisation is missing: the one named here.'}

export const ShowPlanned = createContext(!readOnly)
export const useShowPlanned = () => useContext(ShowPlanned) && !readOnly

// `text` is what the state names: what is available, why it is only planned, the RC or ADR that decides, or the one
// authorisation that is missing. `action`: the control that is disabled for it; `children`: how to go on.
export function Availability({state,text,action,children}:{state:State, text:string, action?:string, children?:ReactNode}) {
  const reason = useId(), shown = useShowPlanned()
  if (!shown && (state === 'planned' || state === 'decision')) return null
  return <span className={'availability ' + state}>
    {action && <button type="button" disabled aria-describedby={reason}>{action}</button>}
    <Mark className="mark" id={reason} means={MEANS[state]}><strong>{MARKS[state]}</strong> · {state === 'restricted' && 'needs '}{text}</Mark>{children}
  </span>
}
