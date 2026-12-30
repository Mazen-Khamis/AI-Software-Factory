// The engineering graph of a project in three views: overview (everything), focus (a record and what it touches) and impact (a
// record and everything that rests on it). The table below the drawing holds the same records and leads the same way.
import {useEffect,useMemo,useRef,useState} from 'react'
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {LINK_STATES,NoProject} from './Engineering'
import {graphOf,shownIn,type Graph,type Mode} from './graph'
import {Badge,Resource,Status,Value,short} from './shared'

const MODES:[Mode,string,string][] = [['overview','Overview','every record of the chains'], ['focus','Focus','the chosen record and what it touches'],
  ['impact','Impact','the chosen record and everything that rests on it: what may have to be made again when it changes']]

export function GraphScreen({project,query,task}:{project?:string, query:string, task?:string}) {
  const loaded = useResource('lifecycle', project && 'projects/' + encodeURIComponent(project) + '/lifecycle' + query)
  if (!project) return <NoProject title="Graph"/>
  return <Card title={'Engineering graph of ' + project}><Resource of={loaded} title="Graph">{data => {
    const graph = graphOf({...data, tasks:data.tasks.filter(row => !task || row.id === task)})
    return !graph.nodes.length ? <p className="dim">No record yet. The graph grows with the first task.</p> :
      readOnly ? <Listed graph={graph}/> : <Explorer graph={graph}/>
  }}</Resource></Card>
}

function Explorer({graph}:{graph:Graph}) {
  const [mode,view] = useState<Mode>('overview')
  const [picked,choose] = useState<string>()
  const chosen = (graph.nodes.find(node => node.id === picked) ?? graph.nodes[0]).id
  const shown = shownIn(graph,mode,chosen)
  return <><article>
    <div className="controls" role="group" aria-label="View of the graph">{MODES.map(([id,name]) =>
      <button key={id} type="button" aria-pressed={mode === id} onClick={() => view(id)}>{name}</button>)}
      <span className="dim">{MODES.find(([id]) => id === mode)![2]}</span></div>
    <Drawing graph={shown} chosen={chosen} choose={choose} named={mode !== 'overview'}/>
  </article><Listed graph={shown} chosen={chosen} choose={choose}/></>
}

type Props = {graph:Graph, chosen:string, choose:(id:string) => void}

// The overview names link and result in large letters, since all of it is on one screen; the closer views name the record too.
function Drawing({graph,chosen,choose,named}:Props & {named:boolean}) {
  const container = useRef<HTMLDivElement>(null)
  const [failed,fail] = useState(false)
  const key = JSON.stringify(graph)                          // the same records after a refresh are not drawn again
  const drawn = useMemo(() => ({arrows:graph.arrows, nodes:graph.nodes.map(node =>
    ({...node, size:named ? 12 : 16, label:[node.kind, ...(named ? [short(node.record).replace(/(Z-)/,'$1\n')] : []), (node.result ?? node.state).replaceAll('_',' ')].join('\n')}))}),[key,named])
  useEffect(() => {
    let gone = false, stop:(() => void)|undefined
    import('./drawing').then(({draw}) => { if (!gone) stop = draw(container.current!,drawn,chosen,choose) }).catch(() => fail(true))
    return () => { gone = true; stop?.() }
  },[drawn,chosen,choose])
  if (failed) return <p role="alert">The graph could not be drawn. The table holds the same records.</p>
  return <div className="drawing" ref={container} role="img" aria-label="Drawing of the graph; the table below holds the same records"/>
}

// The same graph as a table: every record with what leads to it and what it leads to. The public view has only this, and chooses nothing.
function Listed({graph,chosen,choose}:{graph:Graph} & Partial<Props>) {
  const named = (ids:string[]) => ids.length ? ids.map(id => { const node = graph.nodes.find(one => one.id === id)!
    return <div key={id}>{node.kind} <Value of={node.record} format={short}/></div> }) : <span className="dim">–</span>
  return <table><thead><tr>{['Link','Record','State','Follows from','Leads to'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{graph.nodes.map(({id,kind,record,tasks,state,result}) => <tr key={id} aria-selected={id === chosen || undefined}>
      <td>{kind}<br/><span className="dim">{tasks.join(', ')}</span></td>
      <td>{choose ? <button type="button" className="plain" aria-pressed={id === chosen} onClick={() => choose(id)}><Value of={record} format={short}/></button> :
        <Value of={record} format={short}/>}</td>
      <td>{state === 'earlier' ? <Badge tone="dim">○ Earlier</Badge> : <Badge tone={state}>{LINK_STATES[state as keyof typeof LINK_STATES] ?? state}</Badge>}
        {result && <> <Status of={result.replaceAll('_',' ')}/></>}</td>
      <td>{named(graph.arrows.filter(arrow => arrow.to === id).map(arrow => arrow.from))}</td>
      <td>{named(graph.arrows.filter(arrow => arrow.from === id).map(arrow => arrow.to))}</td>
    </tr>)}</tbody></table>
}
