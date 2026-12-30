// The brief of a decision in the six parts of the vision (section 9, "How a decision is prepared"), as far as the records hold
// them. No record holds the others yet, so they are planned (G-12): nothing here recommends, weighs or decides.
import type {ReactNode} from 'react'
import type {Inbox} from '../generated/inbox'
import type {Lifecycle,Link} from '../generated/lifecycle'
import {operations,type Op} from './actions'
import {Availability,useShowPlanned} from './Availability'
import {readOnly,useResource,type Loaded} from './data'
import {Records} from './Engineering'
import {Facts,Said,Value,ready,usd,when} from './shared'

type Item = Inbox['items'][number]
export const OPTIONS:Record<Item['kind'],Op[]> = {approve_plan:['approvePlan'], run_plan:['startPlan'], approve_states:['approveStates'],
  approve_change:['approveChange','rejectChange'], blocker:['decideBlockerRetry','decideBlockerAbandon'], merge:['mergeChange'], open_run:['resumeRun','verifyRun'],
  answer_draft:['answerQuestions'], approve_draft:['approveDraft','rejectDraft'], renew_draft:['submitIntent']}
const optionsOf = (item:Item):Op[] => item.kind === 'approve_draft' && item.plan ? ['approvePlanDraft','rejectDraft'] : OPTIONS[item.kind]

const Missing = ({part}:{part:string}) => <Availability state="planned" text={part + ' · no record holds it, FR missing (G-12)'}/>

export function Brief({item,query,open}:{item:Item, query:string, open:boolean}) {
  const chains = useResource('lifecycle', 'projects/' + encodeURIComponent(item.project) + '/lifecycle' + query)
  const planned = useShowPlanned()
  const rows:[string,ReactNode][] = [
    ['1 · What and why now', <><Said text={item.reason}/>{item.since && <> · since {when(item.since)}</>}</>],
    ...(readOnly ? [] : [['2 · Options', <>{optionsOf(item).map(op => <p key={op}><b>{operations[op].label}</b> · {operations[op].effect}</p>)}<p>Or leave it waiting.</p></>]] as [string,ReactNode][]),
    ...(planned ? [['3 · Recommendation', <Missing part="a recommendation with its reason"/>]] as [string,ReactNode][] : []),
    ['4 · Evidence', <Evidence item={item} chains={chains} query={query}/>],
    ['5 · Consequences, risks, cost', <><Cost item={item} chains={chains}/> {planned && <Missing part="risks"/>}</>],
    ['6 · If nobody decides', 'The work waits. The factory never decides in the owner’s place.']
  ]
  return <details className="brief" open={open || undefined}><summary>Decision brief</summary><Facts rows={rows}/></details>
}

const linksOf = (chains:Loaded<Lifecycle>, item:Item) => ready(chains)?.tasks.find(task => task.id === item.task)?.links

// What the chain of the task holds about this very run: how its verification ended and what the reviewing roles found. Without a
// run the decision is about the task itself: its requirement and its tests.
function Evidence({item,chains,query}:{item:Item, chains:Loaded<Lifecycle>, query:string}) {
  if (chains.state === 'loading') return <span role="status">Loading the chain…</span>
  const links = linksOf(chains,item), names:Link['id'][] = item.run ? ['results','review'] : ['requirement','tests']
  const found = links?.filter(link => names.includes(link.id)).map(link =>
    ({id:link.id, entries:[...link.current,...link.history].filter(entry => !item.run || entry.run === item.run)})).filter(link => link.entries.length)
  if (!found?.length) return <>{item.record ? <Value of={item.record}/> : 'none'} <span className="dim">· {links ? 'the chain of the task holds nothing more about it' : 'the chain of the task is not available'}</span></>
  return <>{found.map(link => <Records key={link.id} of={link.entries} link={link.id} place={{project:item.project, task:item.task, query}}/>)}</>
}

function Cost({item,chains}:{item:Item, chains:Loaded<Lifecycle>}) {
  const code = linksOf(chains,item)?.find(link => link.id === 'code')
  const spent = item.run && [...code?.current ?? [], ...code?.history ?? []].find(entry => entry.id === item.run)?.estimated_cost_usd
  return typeof spent === 'number' ? <>The run cost <Value of={spent} format={usd}/> USD, an estimate, not billed.</> :
    <span className="dim">{item.run ? 'No cost is recorded for the run.' : 'Nothing was run for it yet.'}</span>
}
