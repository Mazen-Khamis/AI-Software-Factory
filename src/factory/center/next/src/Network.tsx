// The engineering network of a project (FR-202): the records from the requirement to the release in three views, the chosen one
// opened beside them, the same as a list by layer, and the traceability from requirement to merge. The view and the chosen node
// stand in the address, so that every choice is a link. The public view has the list and no drawing.
import {useCallback,useMemo,useState} from 'react'
import type {Network as NetworkData} from '../generated/network'
import {PartNotes} from './Availability'
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {Drawing} from './Drawing'
import {NoProject} from './Engineering'
import type {Held} from './graph-drawing'
import {KINDS,nameOf,placesOf,shownIn,stateOf,type Edge,type Graph,type Kind,type Mode,type Node} from './network'
import {Inspector} from './NetworkNode'
import {link} from './route'
import {Badge,Resource} from './shared'
import {Traceability} from './Traceability'

const MODES:[Mode,string,string][] = [['overview','Overview','every record of the project'], ['focus','Focus','the chosen node and what it is linked to'],
  ['impact','Impact','the chosen node and what follows from it: what may have to be made again when it changes']]
const PARTS:Record<string,string> = {...KINDS, change:'Changes', code_links:'Links in the code', architecture:'Architecture', release:'Release'}

export type Place = {project:string, query:string, view?:string}
const to = (place:Place, node?:string) => link({screen:'network', ...place, node})

export function Network({project,query,node,view}:{project?:string, query:string, node?:string, view?:string}) {
  const loaded = useResource('network', project && 'projects/' + encodeURIComponent(project) + '/network' + query)
  if (!project) return <NoProject title="Engineering network"/>
  const place = {project, query, view}
  return <Resource of={loaded} title="Engineering network">{data => {
    const left = Object.entries(data.cut)
    return <>
      <Card title="Engineering network" count={data.nodes.length || undefined}>
        <PartNotes of={Object.entries(data.parts).map(([name,part]) => [PARTS[name] ?? name,part])}/>
        {left.length > 0 && <p>▲ Not shown, because they are older: {left.map(([kind,count]) => count + ' × ' + (KINDS[kind as Kind] ?? kind).toLowerCase()).join(', ')}.</p>}
        {data.nodes.length > 0 && <Explorer data={data} place={place} chosen={node}/>}
      </Card>
      {data.nodes.length > 0 && <Traceability data={data} place={place}/>}
    </>
  }}</Resource>
}

function Explorer({data,place,chosen:id}:{data:NetworkData, place:Place, chosen?:string}) {
  const chosen = data.nodes.find(node => node.id === id), wanted = MODES.find(([mode]) => mode === place.view)?.[0] ?? 'overview'
  const mode = chosen ? wanted : 'overview'
  const shown = useMemo(() => shownIn(data,mode,chosen),[data.nodes,data.edges,mode,mode === 'overview' || chosen])
  return <article>
    <nav className="controls" aria-label="View of the network">{MODES.map(([one,name]) =>
      <a key={one} className="button" href={to({...place, view:one === 'overview' ? undefined : one},id)} aria-current={one === wanted ? 'true' : undefined}>{name}</a>)}
      <span className="dim">{mode === wanted ? MODES.find(([one]) => one === mode)![2] : 'Choose a node first: this view starts from it. Until then everything is shown.'}</span></nav>
    <div className="explorer network">
      <div>{!readOnly && <Drawn graph={shown} data={data} place={place} chosen={chosen?.id} fresh={mode === 'overview' ? mode : mode + chosen!.id}/>}
        <Listed graph={shown} layers={data.layers} place={place} chosen={chosen?.id}/></div>
      <div className="inspector" tabIndex={0} role="region" aria-label="The chosen node" aria-live="polite">
        {chosen ? <Inspector key={chosen.id} node={chosen} graph={data} place={place}/> :
          id ? <p>◇ The network has no node <code>{id}</code>. It may have been replaced since the address was made. <a href={to(place)}>Show everything</a></p> : <Legend/>}</div>
    </div>
  </article>
}

const Legend = () => <><p>Choose a node to read what it holds.</p>
  <ul className="legend"><li>Top to bottom: from the requirement to the release</li><li>━ Line: stated by a file, a record or Git</li>
    <li>╌ Dashed line: found in the code by a tool</li><li>╌ Dashed border: of an earlier run</li></ul></>

type Shown = {graph:Graph, place:Place, chosen?:string}

// `fresh`: what starts at the first look again; within one view the drawing stays where it was moved to.
function Drawn({graph,data,place,chosen,fresh}:Shown & {data:NetworkData, fresh:string}) {
  const held = useMemo<Held>(() => ({}),[fresh])
  const load = useCallback(async () => (await import('./graph-drawing')).paintNetwork(placesOf(graph,data.layers),id => { location.hash = to(place,id) },held),
    [graph,held,place.project,place.query,place.view])
  return <Drawing load={load} label="the network" movable chosen={chosen}/>
}

export function State({of}:{of:Node}) {
  const state = stateOf(of)
  return state ? <Badge tone={state.tone}>{state.word}</Badge> : null
}

export function NodeLink({of,place}:{of:Node, place:Place}) {
  return <a href={to(place,of.id)} title={of.ref}>{nameOf(of)}</a>
}

// The same as the drawing: every node by layer with every edge above and below it. It is made when it is opened first.
function Listed({graph,layers,place,chosen}:Shown & {layers:NetworkData['layers']}) {
  const [opened,opens] = useState(readOnly)
  return <details open={readOnly || undefined} onToggle={event => { if (event.currentTarget.open) opens(true) }}><summary>The same as a list</summary>
    {opened && <table className="layers"><thead><tr>{['Record','Title','State','Follows from','Leads to'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <Layers {...{graph,layers,place,chosen}}/></table>}</details>
}

function Layers({graph,layers,place,chosen}:Shown & {layers:NetworkData['layers']}) {
  const {nodes,above,below} = useMemo(() => {
    const above = new Map<string,Edge[]>(), below = new Map<string,Edge[]>()
    const put = (into:Map<string,Edge[]>, id:string, edge:Edge) => into.set(id,[...into.get(id) ?? [], edge])
    for (const edge of graph.edges) { put(above,edge.to,edge); put(below,edge.from,edge) }
    return {nodes:new Map(graph.nodes.map(node => [node.id,node])), above, below}
  },[graph])
  const ends = (edges:Edge[] = [], end:'from'|'to') => edges.length ? edges.map((edge,index) => <div key={index}>
    <span className="dim">{wordsOf(edge)}</span> <NodeLink of={nodes.get(edge[end])!} place={place}/></div>) : <span className="dim">–</span>
  return layers.map(layer => {
    const held = graph.nodes.filter(node => layer.kinds.includes(node.kind))
    return held.length > 0 && <tbody key={layer.id}><tr><th colSpan={5} scope="rowgroup">{layer.id}</th></tr>
      {held.map(node => <tr key={node.id} aria-selected={node.id === chosen || undefined}>
        <td><NodeLink of={node} place={place}/>{node.earlier && <><br/><span className="dim">earlier</span></>}</td><td>{node.title}</td><td><State of={node}/></td>
        <td>{ends(above.get(node.id),'from')}</td><td>{ends(below.get(node.id),'to')}</td></tr>)}</tbody>
  })
}

// What an edge says, read from the upper node to the lower one; one that a tool found in the code says so.
export const wordsOf = ({kind,certainty,provenance}:Edge) => (kind === 'planned_in' ? 'in the plan' : kind.replaceAll('_',' ')) + (certainty === 'derived' ? ' · derived' + (provenance ? ', ' + provenance.toLowerCase() : '') : '')
