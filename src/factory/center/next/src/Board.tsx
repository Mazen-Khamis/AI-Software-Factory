// Tasks and releases as a board (function map 3.3): each column is a state the core derives from the records, so nothing is moved by
// hand. A card says which link of its chain comes next, in the words of the core.
import type {Lifecycle} from '../generated/lifecycle'
import {Availability} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {NoProject} from './Engineering'
import {link} from './route'
import {Badge,Resource,Said,Value,short} from './shared'

type Task = Lifecycle['tasks'][number]
type Place = {project:string, query:string}
const COLUMNS:[Task['status'],string,string][] = [[null,'○ Draft','not on the default branch yet'], ['not approved','▲ Not approved','its states wait for the owner'],
  ['approved','● Approved','may be run'], ['implemented','▲ Implemented','a run completed'], ['verified','● Verified','its evidence passed'], ['stale','■ Stale','its states changed since']]
const TONES:Record<string,string> = {'not approved':'attention', approved:'ok', implemented:'attention', verified:'ok', stale:'blocked'}

export function Board({project,query}:{project?:string, query:string}) {
  const loaded = useResource('lifecycle', project && 'projects/' + encodeURIComponent(project) + '/lifecycle' + query)
  if (!project) return <NoProject title="Tasks & Releases"/>
  return <Card title={'Tasks of ' + project}><Resource of={loaded} title="Tasks">{({tasks}) => <>
    <p className="dim">A column is a state of the records; no card is moved by hand. <Availability state="planned" text="a backlog in the owner’s order · FR missing"/></p>
    <div className="board">{COLUMNS.map(([status,name,means]) => {
      const held = tasks.filter(task => task.status === status)
      return <section key={name} aria-label={name}><h3><Badge tone={TONES[status ?? '']}>{name}</Badge> {held.length}</h3><p className="dim">{means}</p>
        {held.map(task => <TaskCard key={task.id} task={task} place={{project,query}}/>)}</section>
    })}</div></>}</Resource></Card>
}

function TaskCard({task,place}:{task:Task, place:Place}) {
  const next = task.links.find(one => !['recorded','absent','planned'].includes(one.state)), merge = task.links.find(one => one.id === 'merge')?.current[0]
  return <article><a href={link({screen:'engineering', task:task.id, ...place})}>{task.id}</a>{task.requirement && <><br/><code className="dim">{task.requirement}</code></>}
    {merge && <p><Badge tone="merged">● Merged</Badge> <Value of={merge.id} format={short}/></p>}
    {next && <p className="dim">Next link · {next.id}{next.reason && <> · <Said text={next.reason}/></>}</p>}</article>
}
