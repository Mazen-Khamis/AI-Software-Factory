// The dialog of every write (FR-174): it names what is signed and the equivalent command, takes the one typed field, and
// sends nothing until the second click. Then it shows the core's answer in full, or follows the job of the server live.
// What it shows may change while it is open (issue #149): then it names what changed and waits for a new look.
import {useEffect,useId,useLayoutEffect,useRef,useState,type ReactNode,type RefObject} from 'react'
import type {Envelope} from '../generated/envelope'
import {FIELD_LABEL,LONGEST,operations,type Operation} from './actions'
import {followJob,isStarted,post,type Followed} from './data'
import type {Shown} from './Dialogs'
import {SignerMark} from './Signer'
import {Answer,Facts,Value,shell,useRefresh,when} from './shared'

type Phase = 'ask'|'sending'|'job'|'answered'
type Seen = [string,string][]                                // the facts as the dialog showed them: name and text
type Box = RefObject<HTMLDivElement|null>
const FOCUSABLE = 'button:not([disabled]),textarea,a[href]'

export function Confirm({onClose,...now}:Shown & {onClose:(answer?:Envelope) => void}) {
  const operation = operations[now.op], field = operation.field
  const [typed,edit] = useState('')
  const [phase,set] = useState<Phase>('ask')
  const [answer,hold] = useState<Envelope>()
  const [job,track] = useState<Followed>()
  const [sent,keep] = useState<Shown>()                      // the answer belongs to what was sent, whatever changes after it
  const refresh = useRefresh()
  const box = useRef<HTMLDivElement>(null)
  const stop = useRef<() => void>(undefined)
  const title = useId()
  const {ids,facts,text} = sent ?? now
  const {changed,look} = useChanges(box)
  const final = answer ?? (job?.answer as Envelope|null) ?? undefined
  useEffect(() => () => stop.current?.(),[])
  useFocus(box, phase, () => { if (phase !== 'sending') onClose(final) })

  async function send() {
    keep(now)
    set('sending')
    const result = await post(operation.path(ids), field ? {[field]:(text ?? typed).trim()} : undefined)
    if (!isStarted(result)) { hold(result); set('answered'); return }
    set('job')
    refresh()                                                // the page behind the dialog shows the job, and follows it on
    stop.current = followJob(result.resource, state => { track(state); if (state.state !== 'running') set('answered') })
  }
  const composed:[string,ReactNode][] = field && text !== undefined ? [[FIELD_LABEL[field] + ' that is sent', <pre key="text">{text}</pre>]] : []
  const waits = !!now.blocked || changed.length > 0 || (!!field && text === undefined && !typed.trim())
  return <div className="backdrop"><div role="dialog" aria-modal="true" aria-labelledby={title} ref={box}>
    <h2 id={title}>{operation.label}?</h2>
    <h3>{signs(operation) ? 'What is signed' : 'What runs'}</h3>
    <Facts rows={[...facts, ['Equivalent command (' + shell() + ')', <code key="command">{operation.command(ids)}</code>], ...composed]}/>
    <WhoSigns operation={operation}/>
    {field && text === undefined && phase === 'ask' && <label>{FIELD_LABEL[field]} (required, at most {LONGEST[field]} characters)
      <textarea rows={field === 'text' ? 8 : 3} maxLength={LONGEST[field]} value={typed} onChange={event => edit(event.target.value)}/></label>}
    {phase === 'ask' && <p className="dim">Nothing is sent until you confirm. The page sends the identifiers{field && ' and the ' + FIELD_LABEL[field].toLowerCase()} and
      nothing else; the core checks everything again and {signs(operation) ? 'signs with the key of the session, or refuses' : 'acts with the recording key, or refuses'}.</p>}
    {phase === 'ask' && now.blocked && <p role="alert">■ Not possible now: {now.blocked}.</p>}
    {phase === 'ask' && !now.blocked && changed.length > 0 && <div role="alert"><p>▲ Changed since you opened this dialog:</p>
      <ul>{changed.map(([name,before]) => <li key={name}>{name}, before: <code>{before || 'not shown'}</code></li>)}</ul>
      <button type="button" onClick={look}>I have read the new values</button></div>}
    {phase === 'sending' && <p role="status">Sending…</p>}
    {job && <p role="status" className={job.state}>Job <Value of={job.job}/> · <strong>{job.state}</strong> · started <Value of={job.started} format={when}/>
      {job.ended && <> · ended <Value of={job.ended} format={when}/></>}</p>}
    {final && <Answer envelope={final}/>}
    {phase === 'answered' && !final && <p role="alert">The job ended without an answer.</p>}
    <div className="actions">
      {phase === 'ask' && <><button type="button" onClick={() => onClose()}>Cancel</button>
        <button type="button" className="primary" disabled={waits} onClick={send}>{operation.label}</button></>}
      {phase === 'job' && <button type="button" onClick={() => onClose()}>Close · the job runs on</button>}
      {phase === 'answered' && <button type="button" onClick={() => onClose(final)}>Close</button>}
    </div>
  </div></div>
}

// An operation of the owner's authority is signed by the key of the session; a pause or a resume of a plan keeps the recording key
// and only counts toward the session (ADR-0022).
const signs = ({owner,kind}:Operation) => !!owner && kind !== 'plan-control'

function WhoSigns({operation}:{operation:Operation}) {
  const {owner,kind} = operation
  return <div className="signer"><h3>Who signs</h3>
    <p>{signs(operation) ? <><SignerMark of="session"/> with the key of the open session, never with the human key</> :
      <>◇ No approval is signed: the factory records it with the recording key{owner && ', and it counts toward the session'}</>}</p>
    <p>{kind ? <>Allowed only if the policy lists <code>{kind}</code></> : 'No clause of the policy is needed'}</p>
  </div>
}

// What the facts of the dialog say now against what they said when somebody last looked, read as they are drawn.
function useChanges(box:Box) {
  const [seen,see] = useState<string>()
  const [drawn,draw] = useState('[]')
  useLayoutEffect(() => {
    const rows = JSON.stringify([...box.current!.querySelector('dl')!.children].map(row => [...row.children].map(cell => cell.textContent)))
    draw(rows)
    see(before => before ?? rows)
  })
  const before = JSON.parse(seen ?? '[]') as Seen, now = JSON.parse(drawn) as Seen
  const told = (rows:Seen, name:string) => rows.find(row => row[0] === name)?.[1]
  const names = [...new Set([...before,...now].map(row => row[0]))]
  return {changed:names.filter(name => told(before,name) !== told(now,name)).map(name => [name, told(before,name)] as const), look:() => see(drawn)}
}

// The focus enters the dialog and stays in it; Escape leaves it. A refresh moves the focus nowhere.
function useFocus(box:Box, phase:Phase, leave:() => void) {
  const last = useRef(leave)
  useEffect(() => { last.current = leave })
  useEffect(() => { box.current!.querySelector<HTMLElement>('textarea,button')?.focus() },[box,phase])
  useEffect(() => {
    const node = box.current!
    function key(event:KeyboardEvent) {
      if (event.key === 'Escape') last.current()
      if (event.key !== 'Tab') return
      const items = [...node.querySelectorAll<HTMLElement>(FOCUSABLE)]
      const edge = event.shiftKey ? items[0] : items[items.length - 1]
      if (items.length && document.activeElement === edge) { (event.shiftKey ? items[items.length - 1] : items[0]).focus(); event.preventDefault() }
    }
    node.addEventListener('keydown',key)
    return () => node.removeEventListener('keydown',key)
  },[box])
}
