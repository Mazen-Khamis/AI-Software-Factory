// A new project (FR-200): its three values, and the dialog of the action "project-create". `inputs` come from the address, where a
// prepared action put them. The core decides whether a name or a confidentiality may be used, and answers with the command to type.
import {useState} from 'react'
import {LONGEST} from './actions'
import {Act} from './Act'
import {Card} from './Card'
import type {Inputs} from './route'

export function NewProject({inputs = {}}:{inputs?:Inputs}) {
  const [given,edit] = useState({name:'', confidentiality:'open', description:'', ...inputs})
  const change = (key:keyof Inputs) => (event:{target:{value:string}}) => edit({...given, [key]:event.target.value})
  const name = given.name.trim(), description = given.description.trim()
  return <Card title="New project"><article>
    <label>Name<input value={given.name} maxLength={100} onChange={change('name')}/></label>
    <label>Description<textarea value={given.description} maxLength={LONGEST.description} onChange={change('description')}/></label>
    <label>Confidentiality<select value={given.confidentiality} onChange={change('confidentiality')}>{['open','restricted','local'].map(level => <option key={level}>{level}</option>)}</select></label>
    <Act op="project-create" ids={{name, confidentiality:given.confidentiality}} text={description} facts={[['Name',name], ['Confidentiality',given.confidentiality]]}
      blocked={name && description ? undefined : 'a name and a description are missing'}/>
    <p className="dim">A project is created in the terminal, because its first commit is signed with the human key. After you confirm, the answer holds the command with these values, to copy.</p>
  </article></Card>
}
