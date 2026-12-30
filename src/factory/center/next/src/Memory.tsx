// The memory of the workspace, or of one project, as a graph (FR-201): projects, requirements, decisions on blockers and findings, as
// the core derives them from the records. The list below holds the same. The owner's own view: the public one has no memory.
import {useCallback,useRef,useState,type ReactNode} from 'react'
import type {Memory as MemoryData} from '../generated/memory'
import {PartNotes} from './Availability'
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {Drawing} from './Drawing'
import type {Held} from './graph-drawing'
import {placesOf} from './memory-places'
import {projectName} from './navigation'
import {link,type Route} from './route'
import {Facts,Resource,Value,short,when} from './shared'

type Node = MemoryData['nodes'][number]
const KINDS:Record<Node['kind'],string> = {project:'▣ Project', requirement:'○ Requirement', decision:'◇ Decision', finding:'△ Finding'}

export function Memory({project,query}:{project?:string, query:string}) {
  const loaded = useResource('memory', readOnly ? undefined : (project ? 'projects/' + encodeURIComponent(project) + '/' : '') + 'memory' + query)
  if (readOnly) return null
  return <Card title={project ? 'Memory of the project' : 'Memory'}><Resource of={loaded} title="Memory">{({nodes,edges,left_out,parts}) => {
    const left = (['requirement','decision','finding'] as const).filter(kind => left_out[kind])
    return <>
      <PartNotes of={[['Projects',parts.projects],['Requirements',parts.requirements],['Decisions',parts.decisions],['Findings',parts.findings]]}/>
      {left.length > 0 && <p>▲ Not shown, because they are older: {left.map(kind => left_out[kind] + ' ' + kind + 's').join(', ')}.</p>}
      {nodes.length > 0 && <Explorer nodes={nodes} edges={edges} query={query}/>}
    </>
  }}</Resource></Card>
}

type Graph = Pick<MemoryData,'nodes'|'edges'>
const nameOf = (node:Node) => node.kind === 'project' ? projectName({id:node.ref, repository:node.text}) : node.ref

// What stands beside a node: its identifier where that is short, and the beginning of its words. A long name may wrap at the same
// signs as elsewhere on the page, here by a space without width.
function labelOf(node:Node) {
  if (node.kind === 'project') return nameOf(node)
  const title = node.kind === 'requirement' ? node.ref : node.kind + (node.severity ? ' · ' + node.severity : '')
  return title + '\n' + (node.text.length > 40 ? node.text.slice(0,39).replace(/\s+\S*$/,'') + '…' : node.text).replace(/[-/\\_:](?=\S)/g,'$&\u200b')
}

function Explorer({nodes,edges,query}:Graph & {query:string}) {
  const [picked,choose] = useState<string>(), held = useRef<Held>({})
  const chosen = nodes.find(node => node.id === picked)
  const key = JSON.stringify([nodes,edges])                  // the same records after a refresh are not drawn again
  const load = useCallback(async () => (await import('./graph-drawing')).paintMemory(placesOf({nodes,edges}).map(node => ({...node, label:labelOf(node)})),edges,choose,held.current),[key])
  return <article>
    <div className="explorer">
      <Drawing load={load} label="the memory" movable chosen={chosen?.id}/>
      <div aria-live="polite">{chosen ? <Details node={chosen} query={query}/> :
        <><p className="dim">Choose a node in the drawing or in the list to read it here.</p>
          <ul className="legend">{Object.values(KINDS).map(kind => <li key={kind}>{kind}</li>)}</ul></>}</div>
    </div>
    <details><summary>The same as a list</summary><Listed {...{nodes,edges,choose}} chosen={chosen?.id}/></details>
  </article>
}

// The screen that shows the record of a node in its place.
const placeOf = ({kind,project,task,run}:Node):[string,Partial<Route>] => kind === 'project' ? ['Open the project',{screen:'project', project}] :
  kind === 'requirement' ? ['Open it in the traceability',{screen:'traceability', project}] :
  kind === 'finding' && task ? ['Open the chain of its task',{screen:'engineering', project, task}] :
  ['Open its task',{screen:'project', project, task:task ?? undefined, run:run ?? undefined}]

function Details({node,query}:{node:Node, query:string}) {
  const [words,to] = placeOf(node)
  const more:[string,string|null][] = [['Task',node.task], ['Run',node.run], ['Severity',node.severity], ['File',node.file]]
  return <><h3>{KINDS[node.kind]}</h3><p>{node.text}</p>
    <Facts rows={[['Record', <Value of={nameOf(node)}/>], ['Since', <Value of={node.at} format={when}/>],
      ...more.filter(([,value]) => value).map(([name,value]):[string,ReactNode] => [name, <Value of={value}/>]), ['Source', <Source of={node}/>]]}/>
    <p><a href={link({...to, query})}>{words} →</a></p></>
}

const Source = ({of:{source}}:{of:Node}) => <><Value of={source.path}/> at <Value of={source.commit} format={short}/></>

function Listed({nodes,edges,chosen,choose}:Graph & {chosen?:string, choose:(id:string) => void}) {
  const about = new Map(edges.map(({from,to}) => [from, nodes.find(node => node.id === to)!]))
  return <table><thead><tr>{['Kind','Record','Words','Project','Belongs to','Since','Source'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{nodes.map(node => <tr key={node.id} aria-selected={node.id === chosen || undefined}>
      <td>{KINDS[node.kind]}</td>
      <td><button type="button" className="plain" aria-pressed={node.id === chosen} onClick={() => choose(node.id)}><Value of={nameOf(node)}/></button></td>
      <td>{node.text}</td><td><Value of={node.project}/></td><td><Value of={about.has(node.id) ? nameOf(about.get(node.id)!) : null}/></td>
      <td><Value of={node.at} format={when}/></td><td><Source of={node}/></td></tr>)}</tbody></table>
}
