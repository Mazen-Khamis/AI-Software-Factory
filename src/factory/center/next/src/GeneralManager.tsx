// The conversation with the General Manager (FR-197): what was asked and answered, as the core keeps it.
import type {Conversation as ConversationData} from '../generated/conversation'
import {Availability} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {usd,Resource,when} from './shared'

export function GeneralManager({query}:{query:string}) {
  const loaded = useResource('conversation', 'manager' + query)
  return <Card title="General Manager"><Resource of={loaded} title="Conversation">{data => <Conversation of={data}/>}</Resource></Card>
}

// What a manager was asked and what it answered, as text: the words of a model.
export function Conversation({of}:{of:ConversationData}) {
  const {conversation} = of.meter
  return <>
    {of.refused ? <p><Availability state="unavailable" text={of.refused}/></p> : !of.configured && <p><Availability state="restricted" text="a key of the model, given when the server starts"/></p>}
    {of.turns.map(turn => <article key={turn.id}><p><strong>{turn.question}</strong> <span className="dim">{when(turn.at)}</span></p>
      <p>{turn.answer ?? <Availability state="unavailable" text={turn.error?.text ?? 'no answer was written'}/>}</p></article>)}
    {!of.turns.length && <p><Availability state="no_data" text="nothing was asked yet"/></p>}
    <p className="dim">{conversation.questions} questions · {conversation.estimated_cost_usd === null ? 'no estimate of the cost' : usd(conversation.estimated_cost_usd) + ' USD, estimated'}</p>
    <p><Availability state="planned" text="asking and opening what is prepared, on this page"/></p>
  </>
}
