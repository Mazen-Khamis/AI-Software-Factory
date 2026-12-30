// The engineering network of a project (FR-202): its nodes in the order of the core, from the requirement to the release.
import {Availability,PartNotes} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {NoProject} from './Engineering'
import {link} from './route'
import {Resource,Value,short} from './shared'

export function Network({project,query}:{project?:string, query:string}) {
  const loaded = useResource('network', project && 'projects/' + encodeURIComponent(project) + '/network' + query)
  if (!project) return <NoProject title="Network"/>
  return <Card title={'Engineering network of ' + project}><Resource of={loaded} title="Network">{({nodes,parts}) => <>
    <PartNotes of={Object.entries(parts)}/>
    {nodes.length > 0 && <table><thead><tr>{['Kind','Record','Title','State'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{nodes.map(node => <tr key={node.id}><td>{node.kind}</td><td><Value of={node.ref} format={short}/></td><td>{node.title}</td><td><Value of={node.state}/></td></tr>)}</tbody></table>}
    <p><Availability state="planned" text="the drawing with focus and impact, and what a node holds"/> <a href={link({screen:'graph', project, query})}>The graph of the chains →</a></p>
  </>}</Resource></Card>
}
