// The Operations Manager of a project, a card on its overview (FR-198): the conversation of this project only.
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {Conversation} from './Conversation'
import {Resource} from './shared'

export function OperationsManager({project,query}:{project:string, query:string}) {
  const loaded = useResource('conversation', readOnly ? undefined : 'projects/' + encodeURIComponent(project) + '/manager' + query)
  if (readOnly) return null
  return <Card title="Operations Manager"><Resource of={loaded} title="Conversation">{data => <Conversation of={data} query={query}/>}</Resource></Card>
}
