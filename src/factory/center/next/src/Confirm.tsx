// The dialog of every write (FR-174): it names what is signed and the equivalent command, takes the one typed field, and
// sends nothing until the second click. Then it shows the core's answer in full, or follows the job of the server live.
import {useEffect,useId,useRef,useState,type ReactNode} from 'react'
import type {Envelope} from '../generated/envelope'
import {FIELD_LABEL,LONGEST,operations,type Ids,type Op} from './actions'
import {followJob,isStarted,post,type Followed} from './data'
import {Answer,Facts,Value,shell,when} from './shared'

type Phase = 'ask'|'sending'|'job'|'answered'
const FOCUSABLE = 'button:not([disabled]),textarea,a[href]'

type Props = {op:Op, ids:Ids, facts:[string,ReactNode][], text?:string, onClose:(answer?:Envelope) => void}

export function Confirm({op,ids,facts,text,onClose}:Props) {
  const operation = operations[op]
  const [typed,edit] = useState(text ?? '')
  const [phase,set] = useState<Phase>('ask')
  const [answer,hold] = useState<Envelope>()
  const [job,track] = useState<Followed>()
  const box = useRef<HTMLDivElement>(null)
  const stop = useRef<() => void>(undefined)
  const title = useId()
  useEffect(() => () => stop.current?.(),[])
  useEffect(() => {                                         // the focus stays in the dialog; Escape closes it, not while sending
    const node = box.current!
    node.querySelector<HTMLElement>('textarea,button')?.focus()
    function key(event:KeyboardEvent) {
      if (event.key === 'Escape' && phase !== 'sending') onClose(answer ?? (job?.answer as Envelope|null) ?? undefined)
      if (event.key !== 'Tab') return
      const items = [...node.querySelectorAll<HTMLElement>(FOCUSABLE)]
      const edge = event.shiftKey ? items[0] : items[items.length - 1]
      if (items.length && document.activeElement === edge) { (event.shiftKey ? items[items.length - 1] : items[0]).focus(); event.preventDefault() }
    }
    node.addEventListener('keydown',key)
    return () => node.removeEventListener('keydown',key)
  },[phase,answer,job,onClose])

  async function send() {
    set('sending')
    const result = await post(operation.path(ids), operation.field ? {[operation.field]:typed.trim()} : undefined)
    if (!isStarted(result)) { hold(result); set('answered'); return }
    set('job')
    stop.current = followJob(result.resource, state => { track(state); if (state.state !== 'running') set('answered') })
  }
  const final = answer ?? (job?.answer as Envelope|null) ?? undefined
  const field = operation.field
  return <div className="backdrop"><div role="dialog" aria-modal="true" aria-labelledby={title} ref={box}>
    <h2 id={title}>{operation.label}?</h2>
    <Facts rows={[...facts, ['Equivalent command (' + shell() + ')', <code key="command">{operation.command(ids)}</code>]]}/>
    {field && text !== undefined && <><p>{FIELD_LABEL[field]} that is sent</p><pre>{text}</pre></>}
    {field && text === undefined && phase === 'ask' && <label>{FIELD_LABEL[field]} (required, at most {LONGEST[field]} characters)
      <textarea rows={field === 'text' ? 8 : 3} maxLength={LONGEST[field]} value={typed} onChange={event => edit(event.target.value)}/></label>}
    {phase === 'ask' && <p className="dim">Nothing is sent until you confirm. The page sends the identifiers{field && ' and the ' + FIELD_LABEL[field].toLowerCase()} and
      nothing else; the core checks everything again and {operation.owner ? 'signs with the key of the session, or refuses' : 'acts with the recording key, or refuses'}.</p>}
    {phase === 'sending' && <p role="status">Sending…</p>}
    {job && <p role="status" className={job.state}>Job <Value of={job.job}/> · <strong>{job.state}</strong> · started <Value of={job.started} format={when}/>
      {job.ended && <> · ended <Value of={job.ended} format={when}/></>}</p>}
    {final && <Answer envelope={final}/>}
    {phase === 'answered' && !final && <p role="alert">The job ended without an answer.</p>}
    <div className="actions">
      {phase === 'ask' && <><button type="button" onClick={() => onClose()}>Cancel</button>
        <button type="button" className="primary" disabled={!!field && !typed.trim()} onClick={send}>{operation.label}</button></>}
      {phase === 'job' && <button type="button" onClick={() => onClose()}>Close · the job runs on</button>}
      {phase === 'answered' && <button type="button" onClick={() => onClose(final)}>Close</button>}
    </div>
  </div></div>
}
