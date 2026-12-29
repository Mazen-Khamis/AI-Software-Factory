// The few elements that show a value. Nothing here fetches and nothing here decides: a value is shown as the core gives it,
// or as "not available" (FR-164).
import {Fragment,createContext,useContext,useState,type ReactNode} from 'react'
import type {Envelope} from '../generated/envelope'
import type {Workflow} from '../generated/workflow'
import {NOT_IN_SNAPSHOT,readOnly,type Loaded} from './data'

export const Refresh = createContext<() => void>(() => {})
export const useRefresh = () => useContext(Refresh)
const NOT_AVAILABLE = 'not available'

export function Value({of,format}:{of:unknown, format?:(value:never) => string}) {
  if (of === undefined) return <span className="dim">{NOT_AVAILABLE}</span>
  if (of === null) return <span className="dim">–</span>
  return <code>{breakable(format ? format(of as never) : String(of))}</code>
}

// An identifier, a path or a hash may wrap after - / \ _ : and nowhere else (RUN-…, PLN-…, SES-…, C:\work\…).
function breakable(text:string) {
  return text.split(/(?<=[-/\\_:])/).map((part,index) => <Fragment key={index}>{index > 0 && <wbr/>}{part}</Fragment>)
}

export const when = (time:string) => time.replace('T',' ').replace(/:\d\dZ$/,'')
export const short = (text:string) => text.startsWith('sha256:') ? text.slice(0,19) + '…' : /^[0-9a-f]{40}$/.test(text) ? text.slice(0,7) : text
export const usd = (value:number) => value.toFixed(2)

// A state as a word with its shape and its colour (skill command-center-ui); `tone` is the class of tokens it is drawn in.
export function Badge({tone,title,children}:{tone?:string, title?:string, children:ReactNode}) {
  return <strong className={tone} title={title}>{children}</strong>
}

// A state the records name with a bare word: the word gets the shape of its tone.
const SHAPES:[string,string[]][] = [['■',['blocked','failed','refused','rejected','stale']], ['▲',['attention','waiting','active','paused','implemented','open','changes requested']],
  ['●',['ok','completed','verified','merged','done','approved','running','finished','passed']]]
export function Status({of}:{of:string}) {
  return <Badge tone={of.replaceAll(' ','-')}>{SHAPES.find(([,words]) => words.includes(of))?.[0] ?? '◇'} {of}</Badge>
}

const LIGHTS:Record<string,string> = {
  green:'● OK', yellow:'▲ Attention', red:'■ Blocked', grey:'◇ Unknown',
  ok:'● OK', attention:'▲ Attention', blocked:'■ Blocked', unknown:'◇ Unknown'
}

const COLOURS:Record<string,string> = {green:'ok', yellow:'attention', red:'blocked', grey:'unknown'}

// The traffic light of a project: shape, word and colour together, with the reason of the core (skill command-center-ui).
export function Light({of}:{of?:{colour?:string, status?:string, text?:string, rule?:string}}) {
  const tone = of?.status ?? of?.colour
  if (!tone) return <span className="dim">{NOT_AVAILABLE}</span>
  return <Badge tone={COLOURS[tone] ?? tone} title={of?.rule ? of.rule + ': ' + of.text : of?.text}>{LIGHTS[tone] ?? tone}</Badge>
}

// The shell a command with one form is typed in: the server names it in the page it serves (issue #154).
export const shell = () => document.querySelector<HTMLMetaElement>('meta[name=factory-shell]')?.content || 'cmd and PowerShell'

// A command is text to copy, never a control that runs it, and it names its shell: one form, or one each for cmd and
// PowerShell where the core gives two (issue #154). The public snapshot shows none (FR-166).
export function Command({text,powershell}:{text:string, powershell?:string}) {
  if (readOnly) return null
  return powershell ? <><Typed text={text} shell="cmd"/> <Typed text={powershell} shell="PowerShell"/></> : <Typed text={text} shell={shell()}/>
}

function Typed({text,shell}:{text:string, shell:string}) {
  const [message,set] = useState('')
  async function copy() {
    try { await navigator.clipboard.writeText(text); set('Copied') }
    catch { set('Select the command and copy it.') }
  }
  return <span className="command"><small>{shell}</small><code>{text}</code>
    <button type="button" onClick={copy} aria-label={'Copy the command for ' + shell + ': ' + text}>Copy</button><span role="status">{message}</span></span>
}

// Why the last process that followed a plan or a task stopped (issue #151), whoever started it; nothing where none is known.
export function LastStop({of}:{of?:NonNullable<Workflow['requirements'][number]['tasks'][number]['last_stop']>|null}) {
  if (!of) return null
  return <p>Stopped last · <Value of={of.at} format={when}/> · <code>{of.code}</code><br/>{of.text}{of.next_step && !readOnly && <><br/>Next · {of.next_step}</>}
    <br/><span className="dim">{of.record ? <>Recorded · <Value of={of.record}/></> : 'Known on this machine only'}</span></p>
}

export function Facts({rows}:{rows:[string,ReactNode][]}) {
  return <dl className="facts">{rows.map(([name,value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
}

// The answer of the core, in full: its outcome, its error and its next step, and the fields of its data (IR-035: unchanged).
export function Answer({envelope}:{envelope:Envelope}) {
  const done = envelope.outcome === 'done' || envelope.outcome === 'nothing_to_do'
  const scalars = Object.entries(envelope.data ?? {}).filter(([,value]) => typeof value !== 'object' || value === null)
  const rest = Object.fromEntries(Object.entries(envelope.data ?? {}).filter(([,value]) => typeof value === 'object' && value !== null))
  return <div className={done ? 'answer' : 'answer refused'} role={done ? 'status' : 'alert'}>
    <p><Badge tone={done ? 'ok' : 'blocked'}>{done ? '● ' : '■ '}{envelope.outcome}</Badge>
      {envelope.error && <> · {envelope.error.text} <code>{envelope.error.code}</code></>}</p>
    {scalars.length > 0 && <Facts rows={scalars.map(([name,value]) => [name, <Value key={name} of={value}/>])}/>}
    {Object.keys(rest).length > 0 && <details><summary>Details</summary><pre>{JSON.stringify(rest,null,2)}</pre></details>}
    <Next of={envelope.next}/>
  </div>
}

export function Next({of}:{of:Envelope['next']}) {
  if (!of || readOnly) return null
  return <p>Next · {'command' in of ? <Command text={of.command} powershell={of.powershell}/> : of.action}</p>
}

// The loading, missing and error state of a resource (a visitor of the snapshot reads no reason of the core,
// FR-166); `children` draws the normal and the empty state from the data.
export function Resource<T>({of,title,children}:{of:Loaded<T>, title:string, children:(data:T) => ReactNode}) {
  if (of.state === 'loading') return <p role="status">Loading {title}…</p>
  if (of.state === 'missing') return <p className="dim">{title}: {NOT_IN_SNAPSHOT}.</p>
  if (of.state === 'absent') return <p className="dim">{title}: {NOT_AVAILABLE} · this server has no such resource yet.</p>
  if (of.state === 'error' && readOnly) return <p className="dim">{title}: {NOT_AVAILABLE} in this snapshot.</p>
  if (of.state === 'error') return <div role="alert"><p>{title} not available: {of.text}.</p><Next of={of.next}/></div>
  return <>{of.late && !readOnly && <p role="alert">▲ {title} could not be read again: {of.late}. Shown is what was read before.</p>}{children(of.data)}</>
}

export function ready<T>(of:Loaded<T>) {
  return of.state === 'ready' ? of.data : undefined
}

// The state of two resources that stand in for each other: one that is ready, else one that loads, else the first's problem.
export function either(first:Loaded<unknown>, second:Loaded<unknown>):Loaded<unknown> {
  if (first.state === 'ready' || second.state === 'ready') return first.state === 'ready' ? first : second
  return first.state === 'loading' || second.state === 'loading' ? {state:'loading'} : first
}
