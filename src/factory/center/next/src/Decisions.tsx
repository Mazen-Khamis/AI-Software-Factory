// The inbox of the workspace and the decisions of a project, in the two parts of the concept: what is open, and what was decided. The
// part stands in the address.
import type {Part} from './Availability'
import {Inbox} from './Inbox'
import {Plans} from './Plans'
import {link} from './route'
import {Signatures} from './Signatures'

type Props = {project?:string, projects:string[], query:string, view?:string, source?:Part}

export function Decisions({project,projects,query,view,source}:Props) {
  const history = view === 'history'
  const tab = (name:string, to?:string) => <a className="button" href={link({screen:'decisions', project, query, view:to})} aria-current={history === !!to ? 'true' : undefined}>{name}</a>
  return <>
    <nav className="controls" aria-label="Open or decided">{tab('Open')}{tab('History','history')}</nav>
    {history ? <><Signatures projects={projects} query={query} source={source} all/>
      {projects.map(id => <Plans key={id} id={id} query={query} audit/>)}
      <p className="dim">A decision on a blocker is no part of a chain: it is in the <a href={link({screen:'activity', project, query})}>activity</a>.</p></> :
      <Inbox project={project} query={query}/>}
  </>
}
