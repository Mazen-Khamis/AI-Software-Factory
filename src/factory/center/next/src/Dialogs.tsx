// The one open dialog of a screen (FR-174). It lives here and not in the row that opened it: a refresh draws the rows
// again, and may take the row away, while somebody types a reason or reads an answer (issue #149).
import {createContext,useContext,useEffect,useId,useMemo,useState,type ReactNode} from 'react'
import type {Envelope} from '../generated/envelope'
import type {Ids,Op} from './actions'
import {Confirm} from './Confirm'

// What a control says of its operation now. `blocked`: why it cannot be done.
export type Shown = {op:Op, ids:Ids, facts:[string,ReactNode][], text?:string, blocked?:string, inSession?:boolean, onAnswer:(answer:Envelope) => void,
  answer?:(answer:Envelope) => ReactNode}                    // how the answer is drawn, where it is not drawn as every other one
type Host = {show:(owner:string, shown:Shown) => void, update:(owner:string, shown:Shown) => void, leave:(owner:string) => void}
const GONE = 'what this acts on is no longer on the page: it was decided, or it changed'

const Dialog = createContext<Host>({show() {}, update() {}, leave() {}})

export function Dialogs({children}:{children:ReactNode}) {
  const [open,set] = useState<{owner:string, shown:Shown}>()
  const host = useMemo<Host>(() => ({
    show:(owner,shown) => set({owner,shown}),
    update:(owner,shown) => set(held => held?.owner === owner ? {owner,shown} : held),
    leave:owner => set(held => held?.owner === owner ? {owner, shown:{...held.shown, blocked:GONE}} : held)
  }),[])
  return <Dialog value={host}>{children}
    {open && <Confirm {...open.shown} onClose={answer => { set(undefined); if (answer) open.shown.onAnswer(answer) }}/>}
  </Dialog>
}

// Opens the dialog of a control, and tells it at every drawing of the control what is true now.
export function useDialog(shown:Shown) {
  const host = useContext(Dialog), owner = useId()
  useEffect(() => host.update(owner,shown))
  useEffect(() => () => host.leave(owner),[host,owner])
  return () => host.show(owner,shown)
}
