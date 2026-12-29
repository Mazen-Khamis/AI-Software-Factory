// The frame around every screen: the navigation on the left, the bar at the top, the status bar at the bottom.
import type {ReactNode} from 'react'
import type {Portfolio} from '../generated/portfolio'
import {Availability,useShowPlanned} from './Availability'
import {readOnly} from './data'
import {Icon,Mark,type Drawing} from './Icon'
import {SCOPE,TOOLS,WORKSPACE,screens,unbuilt} from './navigation'
import {link,type Route} from './route'
import {when} from './shared'

type Row = Portfolio['projects'][number]
type Place = {route:Route, rows?:Row[]}

export function Navigation({route,rows}:Place) {
  const {project,query} = route
  const planned = useShowPlanned()
  const waiting = rows?.filter(row => !project || row.project.id === project).reduce((sum,row) => sum + row.waiting.length, 0)
  const entry = (key:string, name:string, icon:Drawing, to:Partial<Route>, mark?:ReactNode) =>
    <a key={key} className={unbuilt[key] && 'unbuilt'} href={link({...to, query})} aria-current={key === route.screen ? 'page' : undefined}><Icon of={icon}/><span>{name}</span>{mark}</a>
  const built = (key:string, scope?:string) => entry(key, screens[key], key === 'mission' ? 'overview' : key as Drawing, {screen:key, project:scope},
    key === 'decisions' && !!waiting && <small className="counter" title="What waits for a decision">{waiting}</small>)
  const later = (keys:string[], scope?:string) => planned && keys.map(key => {
    const {name,icon,decision} = unbuilt[key]
    return entry(key, name, icon, {screen:key, project:scope}, <small className={decision ? 'decision' : 'planned'}>{decision ?? 'PLANNED'}{decision && <span className="unseen"> pending decision</span>}</small>)
  })
  return <aside className="side">
    <a className="brand" href="#/"><Mark/>Factory</a>
    <nav aria-label="Factory">
      <Group name="Workspace">{WORKSPACE.built.map(key => built(key))}{later(WORKSPACE.unbuilt)}</Group>
      <Group name={project ?? 'All projects'}>
        {project && entry('project', 'Project', 'projects', {screen:'project', project})}
        {SCOPE.built.map(key => built(key,project))}
        {project && entry('session', 'Session', 'session', {screen:'session', project})}
        {later(SCOPE.unbuilt,project)}</Group>
      {planned && <Group name="Factory tools">{later(TOOLS.unbuilt)}</Group>}
    </nav>
  </aside>
}

function Group({name,children}:{name:string, children:ReactNode}) {
  return <div className="group"><h2>{name}</h2>{children}</div>
}

type Bar = Place & {title:string, children?:ReactNode}

// Where one is: the project, which can be changed here, and the screen; `children` are the controls of the page.
export function TopBar({route,rows,title,children}:Bar) {
  const projects = new Set([...(rows ?? []).map(row => row.project.id), ...(route.project ? [route.project] : [])])     // the chosen one, also while the portfolio is not read
  return <header className="head">
    <label className="switcher"><Icon of="projects"/><span className="unseen">Project</span>
      <select value={route.project ?? ''} onChange={event => {
        location.hash = event.target.value ? link({screen:'project', project:event.target.value, query:route.query}) : link({screen:'mission', query:route.query})
      }}>
        <option value="">All projects</option>
        {[...projects].map(id => <option key={id}>{id}</option>)}
      </select></label>
    <span className="slash" aria-hidden="true">/</span><strong>{title}</strong>
    <div className="controls">{children}</div>
  </header>
}

type Status = Place & {connection:string, planned:boolean, showPlanned:(on:boolean) => void}

export function StatusBar({route,rows,connection,planned,showPlanned}:Status) {
  const connected = connection === 'Connected'
  return <footer className="status">
    <span role="status" className={readOnly ? 'dim' : connected ? 'ok' : 'attention'}>{connected ? '●' : '◇'} {connection}</span>
    {readOnly ? <Availability state="restricted" text="write access"/> : <>
      <Sessions route={route} rows={rows}/>
      <button type="button" role="switch" aria-checked={planned} onClick={() => showPlanned(!planned)}>
        <span aria-hidden="true">{planned ? '◉' : '○'}</span> Show planned</button></>}
  </footer>
}

// The open sessions as the portfolio names them: until when, and how many approvals are left.
function Sessions({route,rows}:Place) {
  if (!rows) return <span className="dim">Session not available</span>
  const open = rows.filter(row => (!route.project || row.project.id === route.project) && row.session.open)
  if (!open.length) return <Availability state="restricted" text="an open session"/>
  return open.map(({project,session}) => <a key={project.id} href={link({screen:'session', project:project.id, query:route.query})}>
    ◐ {project.id} · session until {session.valid_until ? when(session.valid_until) + ' UTC' : 'not available'} · {session.approvals_left ?? 'not available'} approvals left</a>)
}
