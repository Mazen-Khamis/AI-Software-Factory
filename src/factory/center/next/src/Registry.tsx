// The agents of the factory (FR-203): what each one is for, its stage and its model, as the core lists them.
import {Availability,PartNotes,PartValue} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {Resource,Value} from './shared'

export function Registry({query}:{query:string}) {
  const loaded = useResource('agent-registry', 'agent-registry' + query)
  return <Card title="Agents of the factory"><Resource of={loaded} title="Agent Registry">{({agents,parts}) => <>
    <PartNotes of={Object.entries(parts)}/>
    {agents.length > 0 && <table><thead><tr>{['Agent','Stage','For','Model'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{agents.map(agent => <tr key={agent.key}><td>{agent.name} {!agent.built && <Availability state="planned"/>}</td><td>{agent.stage}</td><td>{agent.purpose}</td>
        <td><PartValue of={agent.parts.model}><Value of={agent.model.name}/></PartValue></td></tr>)}</tbody></table>}
    <p><Availability state="planned" text="tools, use and the steps to change an agent, on this page"/></p>
  </>}</Resource></Card>
}
