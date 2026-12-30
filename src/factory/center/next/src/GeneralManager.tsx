// The General Manager (FR-197), a screen of the workspace: the conversation about all projects.
import {Card} from './Card'
import {Conversation} from './Conversation'
import {useResource} from './data'
import {Resource} from './shared'

export function GeneralManager({query}:{query:string}) {
  const loaded = useResource('conversation', 'manager' + query)
  return <Card title="Conversation"><Resource of={loaded} title="Conversation">{data => <Conversation of={data} query={query}/>}</Resource></Card>
}
