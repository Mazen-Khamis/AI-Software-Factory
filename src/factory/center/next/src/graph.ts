// The engineering graph of a project: the records of the nine links as nodes, and what leads to what as arrows. Built from the
// resource `lifecycle` alone; an arrow stands only where a record names the other one or the order of the chain says it (FR-120).
import type {Entry,Lifecycle,Link} from '../generated/lifecycle'

export type Kind = Link['id']
export type Node = {id:string, record:string, kind:Kind, tasks:string[], state:string, result:string|null, x:number, y:number}
export type Arrow = {from:string, to:string}
export type Graph = {nodes:Node[], arrows:Arrow[]}
export type Mode = 'overview'|'focus'|'impact'
const COLUMN = 196, ROW = 96                                 // px between two links and between two records of one link
const BESIDE:Kind[] = ['tests','review']                     // half a row lower: the arrow from the link before to the one after passes above

type Task = Lifecycle['tasks'][number]
const nodeId = (kind:Kind, record:string) => kind + ':' + record
const entriesOf = (task:Task, kind:Kind) => {
  const link = task.links.find(one => one.id === kind)
  return link ? [...link.current, ...link.history] : []
}

export function graphOf({links,tasks}:Pick<Lifecycle,'links'|'tasks'>):Graph {
  const nodes = new Map<string,Node>(), arrows = new Map<string,Arrow>()
  let top = 0
  for (const task of tasks) {
    let rows = 1
    for (const link of task.links) {
      let row = 0
      for (const entry of [...link.current, ...link.history]) {
        const id = nodeId(link.id,entry.id), known = nodes.get(id)
        if (known) { known.tasks.push(task.id); continue }
        nodes.set(id,{id, record:entry.id, kind:link.id, tasks:[task.id], state:link.history.includes(entry) ? 'earlier' : link.state,
          result:entry.result, x:links.indexOf(link.id) * COLUMN, y:top + (row++ + (BESIDE.includes(link.id) ? .5 : 0)) * ROW})
      }
      rows = Math.max(rows,row)
    }
    top += rows * ROW
    for (const [from,to] of arrowsOf(task)) arrows.set(from + '>' + to,{from,to})
  }
  return {nodes:[...nodes.values()], arrows:[...arrows.values()]}
}

function arrowsOf(task:Task):[string,string][] {
  const all = (from:Kind, to:Kind, fits:(from:Entry, to:Entry) => boolean = () => true) =>
    entriesOf(task,from).flatMap(one => entriesOf(task,to).filter(other => fits(one,other)).map(other => [nodeId(from,one.id), nodeId(to,other.id)] as [string,string]))
  const planned = entriesOf(task,'plan').length > 0
  const tests = task.links.find(one => one.id === 'results')?.current ?? []        // an earlier result may be of earlier tests
  return [
    ...all('intent','requirement'), ...all('requirement','plan'), ...all('requirement','tests'),
    ...all(planned ? 'plan' : 'requirement','code'),
    ...all('tests','results',(_,result) => tests.includes(result)),
    ...all('code','results',(run,result) => result.run === run.id), ...all('code','review',(run,review) => review.run === run.id),
    ...all('results','approval',(result,approval) => approval.evidence === result.id),
    ...all('approval','merge',(approval,merge) => approval.result === 'approved' && merge.run === approval.run)
  ]
}

// Everything the arrows lead to from a record: what rests on it, and may have to be made again when it changes.
export function impactOf({arrows}:Graph, id:string):Set<string> {
  const reached = new Set([id])
  for (const one of reached) for (const {from,to} of arrows) if (from === one) reached.add(to)
  return reached
}

const neighboursOf = ({arrows}:Graph, id:string) => new Set([id, ...arrows.flatMap(({from,to}) => from === id ? [to] : to === id ? [from] : [])])

export function shownIn(graph:Graph, mode:Mode, chosen?:string):Graph {
  if (mode === 'overview' || !chosen) return graph
  const kept = mode === 'focus' ? neighboursOf(graph,chosen) : impactOf(graph,chosen)
  return {nodes:graph.nodes.filter(node => kept.has(node.id)), arrows:graph.arrows.filter(({from,to}) => kept.has(from) && kept.has(to))}
}
