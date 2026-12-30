// The dialog of every write (FR-174): it names its class and effect (FR-196), what is signed and the equivalent command, takes the one typed field, and
// sends nothing until the second click. Then it shows the core's answer in full, or follows the job of the server live.
// What it shows may change while it is open (issue #149): then it names what changed and waits for a new look.
import * as Dialog from '@radix-ui/react-dialog'
import {useEffect,useLayoutEffect,useRef,useState,type ReactNode,type RefObject} from 'react'
import type {Envelope} from '../generated/envelope'
import {CLASS_LABEL,FIELD_LABEL,LONGEST,operations,type Operation} from './actions'
import {followJob,isStarted,post,type Followed} from './data'
import type {Shown} from './Dialogs'
import {SignerMark} from './Signer'
import {Answer,Facts,Value,shell,useRefresh,when} from './shared'

type Phase = 'ask'|'sending'|'job'|'answered'
type Seen = [string,string][]                                // the facts as the dialog showed them: name and text
type Box = RefObject<HTMLDivElement|null>

export function Confirm({onClose,...now}:Shown & {onClose:(answer?:Envelope) => void}) {
  const operation = operations[now.op], field = operation.field
  const [typed,edit] = useState('')
  const [phase,set] = useState<Phase>('ask')
  const [answer,hold] = useState<Envelope>()
  const [job,track] = useState<Followed>()
  const [sent,keep] = useState<Shown>()                      // the answer belongs to what was sent, whatever changes after it
  const refresh = useRefresh()
  const box = useRef<HTMLDivElement>(null)
  const told = useRef<HTMLDivElement>(null)
  const stop = useRef<() => void>(undefined)
  const {ids,facts,text} = sent ?? now
  const {changed,look} = useChanges(box)
  const final = answer ?? (job?.answer as Envelope|null) ?? undefined
  useEffect(() => () => stop.current?.(),[])
  const opener = useRef(document.activeElement)
  useEffect(() => {
    box.current!.querySelector<HTMLElement>('textarea,button')?.focus()
    told.current?.scrollIntoView?.()                         // the answer from its beginning, in a dialog that is longer than the window
  },[phase])                                                 // a refresh moves the focus nowhere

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
  // Radix keeps the focus inside and hides the page behind. Its overlay is not used: it writes a style element, which the CSP refuses.
  return <Dialog.Root open onOpenChange={() => { if (phase !== 'sending') onClose(final) }}><Dialog.Portal><div className="backdrop">
    <Dialog.Content ref={box} aria-modal="true" aria-describedby={undefined} onOpenAutoFocus={event => event.preventDefault()}
      onInteractOutside={event => event.preventDefault()}
      onCloseAutoFocus={event => { event.preventDefault(); if (opener.current instanceof HTMLElement) opener.current.focus() }}>
    <Dialog.Title>{operation.label}?</Dialog.Title>
    <h3>{signs(operation) ? 'What is signed' : 'What runs'}</h3>
    <Facts rows={[['Class', CLASS_LABEL[operation.class]], ['Effect', operation.effect], ...facts, ['Equivalent command (' + shell() + ')', <code key="command">{operation.command(ids)}</code>], ...composed]}/>
    <WhoSigns operation={operation} inSession={now.inSession}/>
    {field && text === undefined && phase === 'ask' && <label>{FIELD_LABEL[field]} (required, at most {LONGEST[field]} characters)
      <textarea rows={field === 'text' ? 8 : 3} maxLength={LONGEST[field]} value={typed} onChange={event => edit(event.target.value)}/></label>}
    {phase === 'ask' && <p className="dim">Nothing is sent until you confirm. The page sends the identifiers{field && ' and the ' + FIELD_LABEL[field].toLowerCase()} and
      nothing else; the core checks everything again and {does(operation)}.</p>}
    {phase === 'ask' && now.blocked && <p role="alert">■ Not possible now: {now.blocked}.</p>}
    {phase === 'ask' && !now.blocked && changed.length > 0 && <div role="alert"><p>▲ Changed since you opened this dialog:</p>
      <ul>{changed.map(([name,before]) => <li key={name}>{name}, before: <code>{before || 'not shown'}</code></li>)}</ul>
      <button type="button" onClick={look}>I have read the new values</button></div>}
    {phase === 'sending' && <p role="status">Sending…</p>}
    {job && <p role="status" className={job.state}>Job <Value of={job.job}/> · <strong>{job.state}</strong> · started <Value of={job.started} format={when}/>
      {job.ended && <> · ended <Value of={job.ended} format={when}/></>}</p>}
    {final && <div ref={told}>{now.answer?.(final) ?? <Answer envelope={final}/>}</div>}
    {phase === 'answered' && !final && <p role="alert">The job ended without an answer.</p>}
    <div className="actions">
      {phase === 'ask' && <><button type="button" onClick={() => onClose()}>Cancel</button>
        <button type="button" className="primary" disabled={waits} onClick={send}>{operation.label}</button></>}
      {phase === 'job' && <button type="button" onClick={() => onClose()}>Close · the job runs on</button>}
      {phase === 'answered' && <button type="button" onClick={() => onClose(final)}>Close</button>}
    </div>
  </Dialog.Content></div></Dialog.Portal></Dialog.Root>
}

// An operation of the owner's authority is signed by the key of the session; a pause or a resume of a plan keeps the recording key
// and only counts toward the session (ADR-0022). A pause needs no session; while none is open it needs no clause either (ADR-0019, point 3).
const signs = ({owner,kinds}:Operation) => !!owner && !kinds?.includes('plan-control')

const does = (operation:Operation) => signs(operation) ? 'signs with the key of the session, or refuses' : operation.signed_by === 'nobody' ? 'changes its files on this machine, or refuses' :
  operation.signed_by === 'human key' ? 'answers with the command for the terminal' : 'acts with the recording key, or refuses'

function WhoSigns({operation,inSession}:{operation:Operation, inSession?:boolean}) {
  const {owner,kinds} = operation, bound = owner || inSession
  return <div className="signer"><h3>Who signs</h3>
    <p>{signs(operation) ? <><SignerMark of="session"/> with the key of the open session, never with the human key</> :
      operation.signed_by === 'nobody' ? '◇ Nobody: nothing is signed and nothing is recorded in a project' :
      operation.signed_by === 'human key' ? '◇ You, with the human key, in the terminal: the command center never has this key' :
      <>◇ No approval is signed: the factory records it with the recording key{kinds && bound && ', and it counts toward the session'}</>}</p>
    <p>{kinds?.length && bound ? <>Allowed only if the policy lists <code>{kinds.join(', ')}</code></> : 'No clause of the policy is needed'}</p>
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
