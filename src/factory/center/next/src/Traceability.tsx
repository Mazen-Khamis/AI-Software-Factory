// From each requirement to its merge (FR-120, FR-202): one row per task with the nodes of the network that belong to it, by layer. A
// requirement that no task names stands here with its gap. The network says which task a node belongs to.
import type {Network as NetworkData} from '../generated/network'
import {Card} from './Card'
import {NodeLink,State,type Place} from './Network'
import type {Node} from './network'
import {link} from './route'
import {Badge} from './shared'

const SHOWN = 3                                              // nodes of a cell; the others are folded behind them

export function Traceability({data:{nodes,layers},place}:{data:NetworkData, place:Place}) {
  const [,,...further] = layers, requirements = nodes.filter(node => node.kind === 'requirement')
  const under = (task?:string) => further.map(({id,kinds}) => <td key={id}>{task && <Cell nodes={nodes.filter(node => kinds.includes(node.kind) && node.tasks.includes(task))} place={place}/>}</td>)
  if (!requirements.length) return null
  return <Card title="Traceability"><table className="trace"><thead><tr>{layers.map(({id}) => <th key={id} scope="col">{id}</th>)}</tr></thead>
    <tbody>{requirements.map(one => one.tasks.length ? one.tasks.map((task,index) => {
      const node = nodes.find(other => other.kind === 'task' && other.ref === task)
      return <tr key={one.id + task}>{index === 0 && <th scope="rowgroup" rowSpan={one.tasks.length}><Requirement of={one} place={place}/></th>}
        <td>{node ? <><NodeLink of={node} place={place}/><br/><State of={node}/></> : task}<br/><a href={link({screen:'engineering', project:place.project, task, query:place.query})}>Chain →</a></td>{under(task)}</tr>
    }) : <tr key={one.id}><th scope="row"><Requirement of={one} place={place}/></th><td colSpan={layers.length - 1}><Badge tone="attention">▲ No task</Badge> No task names this requirement, so no test covers it.</td></tr>)}</tbody></table></Card>
}

const Requirement = ({of,place}:{of:Node, place:Place}) => <><NodeLink of={of} place={place}/> <State of={of}/><p>{of.title}</p></>

function Cell({nodes,place}:{nodes:Node[], place:Place}) {
  if (!nodes.length) return <span className="dim">–</span>
  const lines = (some:Node[]) => some.map(node => <div key={node.id}><NodeLink of={node} place={place}/> <State of={node}/></div>)
  return <>{lines(nodes.slice(0,SHOWN))}{nodes.length > SHOWN && <details><summary>{nodes.length - SHOWN} more</summary>{lines(nodes.slice(SHOWN))}</details>}</>
}
