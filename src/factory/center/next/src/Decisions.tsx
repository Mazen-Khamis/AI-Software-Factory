// The inbox of the workspace and the decisions of a project, in the two parts of the concept: what is open, and what was decided. The
// part stands in the address. A draft that waits is no item of the inbox of the core, so it stands below under its own title.
import type {Part} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {STATES,draftsPath,stateWord} from './drafts'
import {Inbox} from './Inbox'
import {Plans} from './Plans'
import {link} from './route'
import {Signatures} from './Signatures'
import {Badge,Resource,Value,when} from './shared'

type Props = {project?:string, projects:string[], query:string, view?:string, source?:Part}

export function Decisions({project,projects,query,view,source}:Props) {
  const history = view === 'history'
  const tab = (name:string, to?:string) => <a className="button" href={link({screen:'decisions', project, query, view:to})} aria-current={history === !!to ? 'true' : undefined}>{name}</a>
  return <>
    <nav className="controls" aria-label="Open or decided">{tab('Open')}{tab('History','history')}</nav>
    {history ? <><Signatures projects={projects} query={query} source={source} all/>
      {projects.map(id => <Plans key={id} id={id} query={query} audit/>)}
      <p className="dim">A decision on a blocker is no part of a chain: it is in the <a href={link({screen:'activity', project, query})}>activity</a>.</p></> :
      <><Inbox project={project} query={query}/>{projects.map(id => <WaitingDrafts key={id} project={id} query={query}/>)}</>}
  </>
}

// The drafts of a project whose next step is the owner's; nothing where none waits.
function WaitingDrafts({project,query}:{project:string, query:string}) {
  const loaded = useResource('drafts', draftsPath(project) + query)
  if (loaded.state === 'loading' || (loaded.state === 'ready' && !loaded.data.drafts.some(draft => draft.waits_for === 'owner'))) return null
  return <Card title={'Drafts that wait · ' + project}><Resource of={loaded} title="Drafts">{({drafts}) =>
    <ul className="queue drafts">{drafts.filter(draft => draft.waits_for === 'owner').map(draft => <li key={draft.task}><Badge tone={STATES[draft.state]?.tone}>{stateWord(draft)}</Badge>{' '}
      <a href={link({screen:'drafts', project, task:draft.task, query})}>{draft.task}</a> <span className="dim">· since <Value of={draft.created} format={when}/></span></li>)}</ul>}</Resource></Card>
}
