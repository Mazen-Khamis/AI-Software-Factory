// What a manager prepared (FR-199, SR-059): each action with its inputs in full and its reason as the words of a model. Nothing here runs
// one: "Open" opens the ordinary dialog of the action with these inputs, and that dialog sends the ordinary request.
import {useEffect,type ReactNode} from 'react'
import type {Conversation} from '../generated/conversation'
import {Act} from './Act'
import {CLASS_LABEL,FIELD_LABEL,operations,type Field,type Ids,type Op} from './actions'
import {Availability} from './Availability'
import {useResource} from './data'
import {link} from './route'
import {Badge,Facts,Value,ready,useRefresh,when} from './shared'

type One = Conversation['prepared'][number]
type Props = {name:string, dismiss:Op, project?:string, query:string}
// The first scope of FR-199. An approval, a merge or a decision on a blocker is never opened from here, whatever an answer holds.
const OPENS:string[] = ['submitIntent','answerQuestions','startPlan','pausePlan','resumePlan','project-create'] satisfies Op[]
const STATES:Record<One['state'],[word:string, tone:string]> = {open:['▲ Open','attention'], expired:['◇ Expired','dim'], out_of_date:['◇ Out of date','dim'], dismissed:['◇ Dismissed','dim']}

export function Prepared({of,...props}:Props & {of:One[]}) {
  const open = of.filter(one => one.state === 'open'), over = of.filter(one => one.state !== 'open')
  useExpiry(open)
  return <div className="prepared"><h3>Prepared actions</h3>
    {open.length ? <p>Nothing of this was done. Open an action to read it; only its own dialog confirms it.</p> : <p><Availability state="no_data" text="no prepared action is open"/></p>}
    {open.map(one => <Item key={one.id} of={one} {...props}/>)}
    {over.length > 0 && <details><summary>No longer open · {over.length}</summary>{over.map(one => <Item key={one.id} of={one} {...props}/>)}</details>}
  </div>
}

// The core says when an action has expired, and no event tells the page: it reads again at that moment.
export function useExpiry(open:One[]) {
  const refresh = useRefresh(), next = Math.min(...open.map(one => Date.parse(one.expires)))
  useEffect(() => {
    const left = next - Date.now()
    if (!Number.isFinite(left) || left <= 0) return
    const timer = setTimeout(refresh,left + 1000)
    return () => clearTimeout(timer)
  },[next])
}

// The reason is what a model wrote, and the page says so wherever it shows it.
export const originOf = (of:One):[string,ReactNode][] => [['Why, in the words of a model', <q>{of.reason}</q>], ['Expires', <Value of={of.expires} format={when}/>]]

function Item({of,name,dismiss,project,query}:Props & {of:One}) {
  const [word,tone] = STATES[of.state], isOpen = of.state === 'open'
  return <article aria-label={of.title}>
    <div className="row"><h4>{of.title}</h4><Badge tone={tone}>{word}</Badge></div>
    {of.why && <p>{of.why}</p>}
    <Facts rows={[['Class', of.action_class ? CLASS_LABEL[of.action_class as keyof typeof CLASS_LABEL] : <Value of={undefined}/>], ['Project', of.project ? <Value of={of.project}/> : 'the workspace'],
      ['Subject', <Subject of={of} query={query}/>], ...Object.entries(of.inputs).filter(([,value]) => value !== of.subject).map(([key,value]) => inputRow(key,value)), ...originOf(of)]}/>
    {isOpen && <div className="controls"><Open of={of} facts={[['Prepared by', 'the ' + name + ', a model'], ...originOf(of)]} query={query}/>
      <Act op={dismiss} label="Dismiss" ids={{project, prepared:of.id}} facts={[['Action', of.title], ['Subject', <Value of={of.subject}/>]]}/></div>}
  </article>
}

const labelOf = (input:string) => FIELD_LABEL[input as Field] ?? input[0].toUpperCase() + input.slice(1)
const inputRow = (input:string, value:string):[string,ReactNode] => [labelOf(input), input in FIELD_LABEL ? <pre>{value}</pre> : <Value of={value}/>]

function Subject({of:{action,project,subject},query}:{of:One, query:string}) {
  const place = subject.startsWith('PLN-') ? {screen:'plans', plan:subject} : action === 'answerQuestions' ? {screen:'drafts', task:subject} : undefined
  return place && project ? <a href={link({...place, project, query})}><Value of={subject}/></a> : <Value of={subject}/>
}

function Open({of,facts,query}:{of:One, facts:[string,ReactNode][], query:string}) {
  const op = OPENS.includes(of.action) ? of.action as Op : undefined, operation = op && operations[op]
  const session = useResource('session', operation?.owner ? 'projects/' + encodeURIComponent(of.project!) + '/session' + query : undefined)
  const label = 'Open: ' + of.title
  if (!op) return <Availability state="unavailable" text="this page opens no such action from a conversation" action={label}/>
  if (op === 'project-create') return <a className="button" href={link({screen:'new-project', inputs:{...of.inputs, prepared:of.id}, query})}>{label}</a>
  const {field} = operation!, {[field ?? '']:text, ...named} = of.inputs
  const ids:Ids = {project:of.project ?? undefined, ...named}
  return <Act op={op} label={label} ids={ids} text={text} session={ready(session)}
    facts={[...Object.entries(ids).map(([key,value]):[string,ReactNode] => [labelOf(key), <Value of={value}/>]), ...facts]}/>
}
