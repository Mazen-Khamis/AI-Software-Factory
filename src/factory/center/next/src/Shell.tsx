// The frame around every screen: the navigation on the left, the bar at the top, the status bar at the bottom.
import type {ReactNode} from 'react'
import type {Portfolio} from '../generated/portfolio'
import {Availability,useShowPlanned,type Part} from './Availability'
import {readOnly} from './data'
import {Icon} from './Icon'
import {FACTORY_CORE,OWN,WORKSPACE,nameOf,sectionsOf,unbuilt,type Section} from './navigation'
import {link,type Route} from './route'
import {when} from './shared'

type Row = Portfolio['projects'][number]
type Place = {route:Route, rows?:Row[]}

const PLAN_ONLY = (screen:string) => Object.hasOwn(unbuilt,screen)
const HIDDEN = (screen:string) => readOnly && (screen === 'intent' || OWN.includes(screen))       // the public view writes nothing (FR-194)

// `source`: whether the projects could be read.
export function Navigation({route,rows,projects = [],source}:Place & {projects?:string[], source?:Part}) {
  const planned = useShowPlanned()
  const waiting = (project?:string) => rows?.filter(row => !project || row.project.id === project).reduce((sum,row) => sum + row.waiting.length, 0)
  const listed = new Set([...projects, ...(route.project ? [route.project] : [])])     // the chosen one, also while no project is read
  const entries = (sections:Section[], project?:string) => sections.map(({name,icon,screens}) => {
    const first = screens.find(screen => !PLAN_ONLY(screen) && !HIDDEN(screen)), count = screens[0] === 'decisions' && waiting(project)
    return first && <a key={name} href={link({screen:first, project, query:route.query})}
      aria-current={project === route.project && screens.includes(route.screen) ? 'page' : undefined}>
      <Icon of={icon}/><span>{name}</span>{!!count && <small className="counter" title="What waits for a decision">{count}</small>}</a>
  })
  return <aside className="side">
    <a className="brand" href={link({query:route.query})}>SYNAPT</a>
    <nav aria-label="Workspace and projects">
      <Group name="Workspace">{entries(WORKSPACE)}</Group>
      <Group name="Projects">{[...listed].map(id => <div key={id} className="tree">
        <a className="project" href={link({screen:'project', project:id, query:route.query})} aria-current={id === route.project ? 'true' : undefined}>
          <Icon of="projects"/><span>{id}</span></a>
        {id === route.project && entries(sectionsOf(id),id)}</div>)}
        {source?.state === 'unavailable' ? <Availability state="unavailable"/> : source && !projects.length && <Availability state="no_data"/>}
        {planned && <div className="core"><Icon of="projects"/><span>{FACTORY_CORE.name}<br/><Availability state="planned" text={FACTORY_CORE.waits}/></span></div>}</Group>
    </nav>
  </aside>
}

function Group({name,children}:{name:string, children:ReactNode}) {
  return <div className="group"><h2>{name}</h2>{children}</div>
}

// The screens of the section one is in: what there is as a strip, what is only planned folded behind it.
export function Screens({route}:{route:Route}) {
  const planned = useShowPlanned()
  const section = sectionsOf(route.project).find(({screens}) => screens.includes(route.screen))
  const to = (screen:string) => <a key={screen} href={link({screen, project:route.project, query:route.query})} aria-current={screen === route.screen ? 'page' : undefined}>{nameOf(screen,route.project)}</a>
  const built = section?.screens.filter(screen => !PLAN_ONLY(screen) && !HIDDEN(screen)) ?? [], later = planned ? section?.screens.filter(PLAN_ONLY) ?? [] : []
  if (!section || built.length + later.length < 2) return null
  return <nav className="screens" aria-label={'Screens of ' + section.name}>{built.map(to)}
    {later.length > 0 && <details open={later.includes(route.screen) || undefined}><summary>◌ Planned · {later.length}</summary>{later.map(to)}</details>}</nav>
}

// Where one is: the workspace or the project, and the screen; `children` are the controls of the page.
export function TopBar({route,title,children}:{route:Route, title:string, children?:ReactNode}) {
  const {project,query} = route
  return <header className="head">
    <a className="crumb" href={link(project ? {screen:'project', project, query} : {query})}>{project ?? 'Workspace'}</a>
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
    ◐ {project.id} · session until {session.valid_until ? when(session.valid_until) : 'not available'} · {session.approvals_left ?? 'not available'} approvals left</a>)
}
