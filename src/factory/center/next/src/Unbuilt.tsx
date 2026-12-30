// The page of a screen that has no source yet: what the function map says it will show and what it waits for. No figure, no example.
import {Availability,type State} from './Availability'
import {Card} from './Card'
import {unbuilt} from './navigation'
import {Facts} from './shared'

export function UnbuiltScreen({screen}:{screen:string}) {
  const {name,decision,adr,builtBy,source:[section,row,shows]} = unbuilt[screen]
  const state:State = decision ? 'decision' : 'planned'
  return <div className={'unbuilt-screen ' + state}><Card title={name}><article>
    <Facts rows={[['Will show', shows], ['Function map', 'section ' + section + ', ' + row], ['Package', builtBy ?? 'none named yet']]}/>
    <Availability state={state} action={'Use ' + name}
      text={decision ? [decision,adr].filter(Boolean).join(' and ') + ' must be decided before it is built' : 'no source delivers this yet, so nothing is shown'}/>
  </article></Card></div>
}
