// Whether something can be used or shown, in the six states every screen shares (FR-161): a word, a shape and a colour, never a
// colour alone. Planned and pending things exist only on the owner's own page, and only while "Show planned" is on: a visitor of the
// public view reads nothing of them (FR-166). "No data" and "Unavailable" are facts of now: no switch hides them.
import {createContext,useContext,useId,type ReactNode} from 'react'
import {NOT_IN_SNAPSHOT,readOnly,type Loaded} from './data'
import {Mark} from './Mark'

export type State = 'available'|'no_data'|'unavailable'|'planned'|'decision'|'restricted'
const MARKS:Record<State,string> = {available:'● Available', no_data:'○ No data', unavailable:'✕ Unavailable', planned:'◌ PLANNED', decision:'◆ Pending decision',
  restricted:'◈ Restricted'}
const MEANS:Record<State,string> = {available:'Works now.', no_data:'The function works; nothing is recorded yet.', unavailable:'Its source cannot be read now.',
  planned:'Not built yet.', decision:'Not built before the owner has decided it.', restricted:'Built, but one authorisation is missing: the one named here.'}

export const ShowPlanned = createContext(!readOnly)
export const useShowPlanned = () => useContext(ShowPlanned) && !readOnly

// `text` is what the state names: what is available, why there is nothing, the RC or ADR that decides, or the one authorisation
// that is missing. Without it the reason stands beside. `action`: the control that is disabled for it; `children`: how to go on.
export function Availability({state,text,action,children}:{state:State, text?:string, action?:string, children?:ReactNode}) {
  const reason = useId(), shown = useShowPlanned()
  if (!shown && (state === 'planned' || state === 'decision')) return null
  return <span className={'availability ' + state}>
    {action && <button type="button" disabled aria-describedby={reason}>{action}</button>}
    <Mark className="mark" id={reason} means={MEANS[state]}><strong>{MARKS[state]}</strong>{text && <> · {state === 'restricted' && 'needs '}{text}</>}</Mark>{children}
  </span>
}

// A part of an answer as the core says it (contract.md, `parts`).
export type Part = {state:'available'|'no_data'|'unavailable', reason:string|null}
const PLANNED = /^planned(: )?/, INCOMPLETE = /^not complete(: )?/

export const stateOf = ({state,reason}:Part):State => state === 'unavailable' && PLANNED.test(reason ?? '') ? 'planned' : state

// The state of a whole answer, for what it holds: undefined while it loads. A request that failed is "Unavailable" with its reason;
// a visitor of the snapshot reads no reason of the core (FR-166).
export function sourceOf(of:Loaded<unknown>):Part|undefined {
  if (of.state === 'loading') return undefined
  if (of.state === 'ready') return {state:'available', reason:null}
  return {state:'unavailable', reason:of.state === 'absent' ? 'this server has no such resource yet' : of.state === 'missing' || readOnly ? NOT_IN_SNAPSHOT : of.text}
}

export function partOf<P extends Record<string,Part>>(of:Loaded<{parts:P}>, name:keyof P):Part|undefined {
  return of.state === 'ready' ? of.data.parts[name] : sourceOf(of)
}

// The value of a part, or its state where it has none; the reason is always said, also beside a value that is not complete.
export function PartValue({of,children}:{of:Part|undefined, children?:ReactNode}) {
  if (!of) return <span role="status" className="dim">Loading…</span>
  const state = stateOf(of), reason = of.reason?.replace(PLANNED,'').replace(INCOMPLETE,'')
  if (state !== 'available') return <Availability state={state} text={reason}/>
  return <>{children}{reason && (INCOMPLETE.test(of.reason!) ? <span className="attention"> ▲ Not complete · {reason}</span> : <span className="dim"> {reason}</span>)}</>
}

// The reasons of several parts in one place, each reason once with the parts it is true for; nothing where every part is complete.
export function PartNotes({of}:{of:[name:string, part:Part|undefined][]}) {
  const planned = useShowPlanned(), notes = new Map<string,{names:string[], part:Part}>()
  for (const [name,part] of of) {
    if (!part?.reason || (stateOf(part) === 'planned' && !planned)) continue
    const key = part.state + part.reason
    notes.set(key,{part, names:[...notes.get(key)?.names ?? [], name]})
  }
  if (!notes.size) return null
  return <ul className="notes">{[...notes].map(([key,{names,part}]) => <li key={key}>{names.join(', ')} · <PartValue of={part}/></li>)}</ul>
}
