// The settings of the workspace (FR-204): every connection as `factory doctor` sees it, what needs a step first, with that step.
// Nothing is changed here; a new look is a GET.
import {useState} from 'react'
import type {Settings as SettingsData} from '../generated/settings'
import {PartValue,type Part} from './Availability'
import {Card} from './Card'
import {answered,fetchEnvelope,useResource} from './data'
import {Badge,Next,Resource,Said,Value,useRefresh,when} from './shared'

type Connection = SettingsData['connections'][number]
type Name = Connection['part']
const PARTS:Record<Name,string> = {machine:'This machine', github:'GitHub', keys:'Keys', models:'Models', projects:'Projects', verification:'Verification', registry:'Registry', sessions:'Sessions'}
const STATES:Record<Connection['state'],[tone:string, words:string]> = {failed:['failed','■ Failed'], warning:['attention','▲ Warning'], off:['dim','○ Off'],
  not_visible:['unknown','◇ Not visible'], ok:['ok','● OK']}
const ORDER = Object.keys(STATES)                            // what needs a step stands first
const rank = (one:Connection) => ORDER.indexOf(one.state)

export function Settings({query}:{query:string}) {
  const loaded = useResource('settings', 'settings' + query)
  return <Resource of={loaded} title="Settings">{({connections,parts,checked}) => {
    const groups = (Object.keys(PARTS) as Name[]).map(name => ({name, part:parts[name], rows:connections.filter(one => one.part === name).sort((a,b) => rank(a) - rank(b))}))
    const first = ({rows}:typeof groups[number]) => rows.length ? rank(rows[0]) : ORDER.indexOf('not_visible')
    return <>
      <Look {...{checked,query}}/>
      {groups.sort((a,b) => first(a) - first(b)).map(group => <Group key={group.name} {...group}/>)}
    </>
  }}</Resource>
}

function Look({checked:{at,running,kept_for_seconds},query}:{checked:SettingsData['checked'], query:string}) {
  const refresh = useRefresh(), [said,say] = useState('')
  async function look() {
    const answer = await fetchEnvelope('settings' + (query ? query + '&' : '?') + 'refresh=1').catch(() => undefined)
    const started = answer && answered(answer) && (answer.data as unknown as SettingsData).checked.running
    say(!answer ? 'The local server does not answer.' : started ? '' : 'No new check was started: the last one is less than 15 seconds old. It is shown here.')
    refresh()
  }
  return <Card title="Connections">
    <article><div className="row"><span role="status">{running ? '◐ A check runs now; its result appears here. ' : ''}Last checked · {at ? <Value of={at} format={when}/> : 'not yet'}</span>
      <button type="button" disabled={running} onClick={look}>Check again</button></div>
      {said && <p role="status">{said}</p>}
      <p className="dim">A result is kept for {kept_for_seconds} seconds; a new check starts at most every 15 seconds. A check only reads. Nothing is changed on this page, and no key is shown.</p></article>
    <p><State of="not_visible"/> This server may not look there, so it does not know. It means neither missing nor OK. Where the terminal can tell, the command stands beside it.</p>
  </Card>
}

const State = ({of}:{of:Connection['state']}) => <Badge tone={STATES[of][0]}>{STATES[of][1]}</Badge>

function Group({name,part,rows}:{name:Name, part:Part, rows:Connection[]}) {
  return <Card title={PARTS[name]}>
    {part.reason && !rows.some(one => one.detail === part.reason) && <p><PartValue of={part}/></p>}
    {rows.length > 0 && <table className="connections"><thead><tr>{['State','Connection','Project','What was found, and the step that fixes it'].map(title => <th key={title} scope="col">{title}</th>)}</tr></thead>
      <tbody>{rows.map((one,index) => <tr key={index}><td><State of={one.state}/></td><td>{one.name}</td><td>{one.project ? <Value of={one.project}/> : <span className="dim">this machine</span>}</td>
        <td><Said text={one.detail || '–'}/><Next of={one.fix}/></td></tr>)}</tbody></table>}
    {!rows.length && !part.reason && <p className="dim">Nothing to show.</p>}
  </Card>
}
