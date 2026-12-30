// The few elements that show a value. Nothing here fetches and nothing here decides: a value is shown as the core gives it,
// or as "not available" (FR-164).
import {Fragment,useCallback,useState,type ReactNode} from 'react'
import {useQueryClient} from '@tanstack/react-query'
import type {Envelope} from '../generated/envelope'
import type {Workflow} from '../generated/workflow'
import {Availability,sourceOf} from './Availability'
import {readOnly,type Loaded} from './data'

// Reads everything the page shows again; what is there stays until the new answers come.
export function useRefresh() {
  const cache = useQueryClient()
  return useCallback(() => { cache.invalidateQueries() },[cache])
}
const NOT_AVAILABLE = 'not available'

export function Value({of,format}:{of:unknown, format?:(value:never) => string}) {
  if (of === undefined) return <span className="dim">{NOT_AVAILABLE}</span>
  if (of === null) return <span className="dim">–</span>
  return <code>{breakable(format ? format(of as never) : when(String(of)))}</code>
}

// An identifier, a path or a hash may wrap after - / \ _ : and nowhere else (RUN-…, PLN-…, SES-…, C:\work\…).
function breakable(text:string) {
  return text.split(/(?<=[-/\\_:])/).map((part,index) => <Fragment key={index}>{index > 0 && <wbr/>}{part}</Fragment>)
}

// Every time that is shown, alone or inside a text of the core: the UTC of the records, and it says so (issue #179). In a text
// that can hold no block below it, such as a title, a command stands without its marks (see `Said`).
export const when = (text:string) => text.replace(MARKED,'$1').replace(/\b(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)Z/g,'$1 $2 UTC')
export const short = (text:string) => text.startsWith('sha256:') ? text.slice(0,19) + '…' : /^[0-9a-f]{40}$/.test(text) ? text.slice(0,7) : text
export const usd = (value:number) => value > 0 && value < .01 ? '< 0.01' : value.toFixed(2)      // a small cost is not zero

// A state as a word with its shape and its colour (skill command-center-ui); `tone` is the class of tokens it is drawn in.
export function Badge({tone,title,children}:{tone?:string, title?:string, children:ReactNode}) {
  return <strong className={tone} title={title}>{children}</strong>
}

// A state the records name with a bare word: the word gets the shape of its tone.
const SHAPES:[string,string[]][] = [['■',['blocked','failed','refused','rejected','stale']], ['▲',['attention','waiting','not approved','active','paused','implemented','open','changes requested']],
  ['●',['ok','completed','verified','merged','done','approved','running','finished','passed']]]
export const shapeOf = (word:string) => SHAPES.find(([,words]) => words.includes(word))?.[0] ?? '◇'
export function Status({of}:{of:string}) {
  return <Badge tone={of.replaceAll(' ','-')}>{shapeOf(of)} {of}</Badge>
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
  return <Badge tone={COLOURS[tone] ?? tone} title={when((of?.rule ? of.rule + ': ' : '') + (of?.text ?? ''))}>{LIGHTS[tone] ?? tone}</Badge>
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

// A sentence of the core. A command inside it stands between two signs of the private use area, with its form for PowerShell behind
// a third where that differs. The server takes these signs out of every text it did not write (`shell.sent`), so what a model or a
// person wrote never becomes a command here. A command is read as a part of the sentence, without a shell, and stands below it alone,
// to copy, with its shell as the label (issue #171). One that ends its sentence stands below only.
const MARKED = /\ue000([^\ue000-\ue002]*)(?:\ue001([^\ue000-\ue002]*))?\ue002/g

export function Said({text}:{text:string}) {
  const found = [...text.matchAll(MARKED)], last = found[found.length - 1]
  if (!last) return <>{when(text)}</>
  const before = text.slice(0,last.index).trimEnd(), after = text.slice(last.index + last[0].length)
  const sentence = (!before || before.endsWith(':')) && !after.replace(/[ .]/g,'') ? before : text
  const forms = new Map(found.map(([,command,powershell]) => [command,powershell]))
  return <>{sentence.split(MARKED).map((part,index) => index % 3 === 0 ? when(part) : index % 3 === 1 && <code key={index}>{part}</code>)}
    <span className="commands">{[...forms].map(([command,powershell]) => <Command key={command} text={command} powershell={powershell}/>)}</span></>
}

// Why the last process that followed a plan or a task stopped (issue #151), whoever started it; nothing where none is known.
export function LastStop({of}:{of?:NonNullable<Workflow['requirements'][number]['tasks'][number]['last_stop']>|null}) {
  if (!of) return null
  return <p>Stopped last · <Value of={of.at} format={when}/> · <code>{of.code}</code><br/><Said text={of.text}/>{of.next_step && !readOnly && <><br/>Next · <Said text={of.next_step}/></>}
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
      {envelope.error && <> · <Said text={envelope.error.text}/> <code>{envelope.error.code}</code></>}</p>
    {scalars.length > 0 && <Facts rows={scalars.map(([name,value]) => [name, <Value key={name} of={value}/>])}/>}
    {Object.keys(rest).length > 0 && <details><summary>Details</summary><pre>{JSON.stringify(rest,null,2)}</pre></details>}
    <Next of={envelope.next}/>
  </div>
}

export function Next({of}:{of:Envelope['next']}) {
  if (!of || readOnly) return null
  return <p>Next · {'command' in of ? <Command text={of.command} powershell={of.powershell}/> : <Said text={of.action}/>}</p>
}

// The loading state of a resource, and "Unavailable" with its reason where it could not be read (a visitor of the snapshot reads no reason of the core,
// FR-166); `children` draws the normal and the empty state from the data.
export function Resource<T>({of,title,children}:{of:Loaded<T>, title:string, children:(data:T) => ReactNode}) {
  if (of.state === 'loading') return <p role="status">Loading {title}…</p>
  if (of.state === 'error' && !readOnly) return <div role="alert"><p>{title} <Availability state="unavailable"/> <Said text={of.text}/></p><Next of={of.next}/></div>
  if (of.state !== 'ready') return <p>{title} <Availability state="unavailable" text={sourceOf(of)!.reason!}/></p>
  return <>{of.late && !readOnly && <p role="alert">{title} <Availability state="unavailable" text="could not be read again; shown is what was read before"/> <Said text={of.late}/></p>}{children(of.data)}</>
}

export function ready<T>(of:Loaded<T>) {
  return of.state === 'ready' ? of.data : undefined
}

// The state of two resources that stand in for each other: one that is ready, else one that loads, else the first's
// problem. A resource this server does not have (issue #176) leaves the other.
export function either(first:Loaded<unknown>, second:Loaded<unknown>):Loaded<unknown> {
  if (first.state === 'absent') return second
  if (first.state === 'ready' || second.state === 'ready') return first.state === 'ready' ? first : second
  return first.state === 'loading' || second.state === 'loading' ? {state:'loading'} : first
}
