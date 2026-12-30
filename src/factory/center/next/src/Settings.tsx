// The settings of the workspace (FR-204): every connection with its state, as `factory doctor` sees it, and the step that fixes it.
import {PartNotes} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {Next,Resource,Said,Status,Value} from './shared'

export function Settings({query}:{query:string}) {
  const loaded = useResource('settings', 'settings' + query)
  return <Card title="Connections"><Resource of={loaded} title="Settings">{({connections,parts}) => <>
    <PartNotes of={Object.entries(parts)}/>
    {connections.length > 0 && <table><thead><tr>{['Part','Connection','State','What was found'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{connections.map((one,index) => <tr key={index}><td>{one.part}{one.project && <><br/><Value of={one.project}/></>}</td><td>{one.name}</td>
        <td><Status of={one.state.replaceAll('_',' ')}/></td><td><Said text={one.detail}/><Next of={one.fix}/></td></tr>)}</tbody></table>}
  </>}</Resource></Card>
}
