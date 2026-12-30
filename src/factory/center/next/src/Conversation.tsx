// The conversation with a manager (FR-197, FR-198): one component for the General Manager and for the Operations Manager of a project.
// What a model answered is text and stays text; a source is a link because the core found it in the records. The meter is that of FR-204.
import {useEffect,useId,useRef,useState,type KeyboardEvent} from 'react'
import type {Conversation as Data} from '../generated/conversation'
import {Act} from './Act'
import {LONGEST,operations,type Op} from './actions'
import {Availability} from './Availability'
import {useExchange,type Exchange,type Turn} from './exchange'
import {Prepared} from './Prepared'
import {link,type Route} from './route'
import {Answer,Command,Value,usd,when} from './shared'

type Source = Turn['sources'][number]
const OPS:Record<Data['manager'],{ask:Op, renew:Op, dismiss:Op}> = {
  'general-manager':{ask:'askGeneralManager', renew:'newGeneralConversation', dismiss:'dismissGeneralAction'},
  'operations-manager':{ask:'askOperationsManager', renew:'newOperationsConversation', dismiss:'dismissOperationsAction'}
}

export function Conversation({of,query}:{of:Data, query:string}) {
  const {name,suggestions,meter,prepared,refused} = of, project = of.project ?? undefined, ops = OPS[of.manager]
  const {now,ask,forget} = useExchange(ops.ask,project)
  const [typed,edit] = useState('')
  const field = useRef<HTMLTextAreaElement>(null), log = useRef<HTMLDivElement>(null), reason = useId()
  const asking = now?.state === 'asking' && !isHeld(now,of.turns), closed = !!refused || !of.configured
  // The answer that just came stands here until the conversation is read again and holds it.
  const turns = now?.state === 'answered' && !of.turns.some(turn => turn.id === now.turn.id) ? [...of.turns,now.turn] : of.turns
  useEffect(() => { log.current!.scrollTop = log.current!.scrollHeight },[turns.length,now?.state])

  async function send(question:string) {
    field.current?.focus()                                   // the button is disabled now and would lose it
    const taken = await ask(question)
    edit(held => taken ? held.trim() === question ? '' : held : held || question)
  }
  const ready = !closed && !asking && !!typed.trim()
  const press = (event:KeyboardEvent) => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && ready) { event.preventDefault(); send(typed.trim()) } }
  return <div className="conversation"><div className="talk">
    <div>
      <div className="log" ref={log} role="log" aria-live="polite" aria-label={'Conversation with the ' + name} tabIndex={0}>
        {turns.map(turn => <TurnView key={turn.id} turn={turn} name={name} prepared={prepared} query={query} again={closed || asking ? undefined : send}/>)}
        {!turns.length && !now && <p><Availability state="no_data" text="nothing was asked yet"/></p>}
        {now?.state === 'failed' && !isTold(now,of.turns) && <article><p><strong>{now.question ?? 'The question asked before'}</strong></p><Answer envelope={now.problem}/>
          {now.question && !closed && <button type="button" onClick={() => send(now.question!)}>Ask again</button>}</article>}
        {asking && <Asking key={now.resource} of={now} name={name}/>}
      </div>
      {closed && <div id={reason}><Closed refused={refused}/></div>}
      <label>Question to the {name}<textarea ref={field} rows={3} value={typed} maxLength={LONGEST.question} disabled={closed} aria-describedby={closed ? reason : undefined}
        onChange={event => edit(event.target.value)} onKeyDown={press}/></label>
      <div className="controls"><button type="button" className="primary" disabled={!ready} onClick={() => send(typed.trim())}>Ask</button>
        <span className="dim">Ctrl+Enter sends · {typed.length} of {LONGEST.question} characters</span>
        {turns.length > 0 && <Act op={ops.renew} ids={{project}} facts={[['Questions that are deleted', <Value of={of.turns.length}/>]]} blocked={asking ? 'a question is being answered' : undefined} onAnswer={forget}/>}</div>
      <ul className="suggestions" aria-label="Suggested questions">{suggestions.map(({id,text}) =>
        <li key={id}><button type="button" disabled={closed || asking} aria-describedby={closed ? reason : undefined} onClick={() => send(text)}>{text}</button></li>)}</ul>
      <p className="dim">{operations[ops.ask].effect}</p>
      <Meter of={meter}/>
    </div>
    <Prepared of={prepared} name={name} dismiss={ops.dismiss} project={project} query={query}/>
  </div></div>
}

// The conversation is sometimes read again before the job says that it ended. A time of the core has whole seconds.
function isHeld({question,since}:Exchange & {state:'asking'}, turns:Turn[]) {
  const last = turns.at(-1)
  return !!last && since !== undefined && (question ?? last.question) === last.question && Date.parse(last.at) + 1000 > since
}

// A question the core kept with its error is read in the conversation; it is not said twice.
function isTold({question,problem}:Exchange & {state:'failed'}, turns:Turn[]) {
  const last = turns.at(-1)
  return !!last?.error && last.question === question && last.error.code === problem.error?.code
}

function Closed({refused}:{refused:string|null}) {
  if (refused) return <p><Availability state="unavailable" text={refused}/></p>
  return <><p><Availability state="restricted" text="FACTORY_ASSISTANT_API_KEY, the key of the model"/></p>
    <p>Set this variable in the terminal to an API key that has a spending limit. Then start the server again: <Command text="factory serve"/> The page never asks for the key.</p></>
}

function TurnView({turn,name,prepared,query,again}:{turn:Turn, name:string, prepared:Data['prepared'], query:string, again?:(question:string) => void}) {
  const {question,answer,error,sources,usage} = turn
  return <article>
    <p><strong>{question}</strong> <span className="dim">{when(turn.at)}</span></p>
    {answer !== null ? <><p className="dim">{name}</p><p className="words">{answer}</p></> : <><p><Availability state="unavailable" text="no answer"/> {error?.text} <code>{error?.code}</code></p>
      {again && <button type="button" onClick={() => again(question)}>Ask again</button>}</>}
    {sources.length > 0 && <p className="sources">Sources · {sources.map(source => <a key={source.project + source.ref} href={link({...placeOf(source), query})}><Value of={source.ref}/></a>)}</p>}
    {turn.prepared.map(id => <p key={id}>▲ Prepared, not done · {prepared.find(one => one.id === id)?.title ?? id}</p>)}
    <p className="dim"><small>{usage.model} · {count(usage.input_tokens)} tokens in · {count(usage.output_tokens)} out · {cost(usage.estimated_cost_usd)}</small></p>
  </article>
}

// The screen of this page that shows what an answer rests on.
const RECORDS:Record<string,string> = {BLK:'decisions', APR:'decisions', REJ:'decisions', EV:'evidence'}
export function placeOf({kind,ref,project}:Source):Partial<Route> {
  const at = {project:project ?? undefined}
  if (kind === 'run') return {...at, screen:'project', run:ref}
  if (kind === 'plan') return {...at, screen:'plans', plan:ref}
  if (kind === 'task') return {...at, screen:'engineering', task:ref}
  if (kind === 'requirement') return {...at, screen:'network', node:'requirement.' + ref}
  return {...at, screen:kind === 'project' ? 'project' : RECORDS[ref.split('-')[0]] ?? 'activity'}
}

// How long it takes is the only thing known of a question that is being answered.
function Asking({of:{question,since},name}:{of:Exchange & {state:'asking'}, name:string}) {
  const [at,tick] = useState(Date.now)
  useEffect(() => { const timer = setInterval(() => tick(Date.now()),1000); return () => clearInterval(timer) },[])
  const seconds = since === undefined ? undefined : Math.max(0,Math.floor((at - since) / 1000))
  return <article><p>{question ? <strong>{question}</strong> : 'A question asked before is still being answered. Yours was not sent; it stands in the field below.'}</p>
    <p className="running">● The {name} reads and answers{seconds !== undefined && <span aria-hidden="true"> · {seconds < 60 ? '' : Math.floor(seconds / 60) + ' min '}{seconds % 60} s</span>}</p></article>
}

const count = (value:number) => value.toLocaleString('en-US')
const cost = (value:number|null) => value === null ? 'cost not known' : usd(value) + ' USD, estimated'

function Meter({of}:{of:Data['meter']}) {
  const rows = [['This conversation',of.conversation],['Today, in UTC',of.day]] as const
  return <table className="meter"><thead><tr>{['Use','Questions','Tokens in','Tokens out','Estimated cost, USD'].map(title => <th key={title} scope="col">{title}</th>)}</tr></thead>
    <tbody>{rows.map(([title,use]) => <tr key={title}><th scope="row">{title}</th><td>{count(use.questions)}</td><td>{count(use.input_tokens)}</td><td>{count(use.output_tokens)}</td>
      <td>{use.estimated_cost_usd === null ? 'not known' : usd(use.estimated_cost_usd)}{use.without_estimate > 0 && <><br/><span className="attention">▲ {use.without_estimate} without an estimate</span></>}</td></tr>)}</tbody></table>
}
