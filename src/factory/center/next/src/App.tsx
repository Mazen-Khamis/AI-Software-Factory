// The shell: the navigation, the project switcher, the screen the address names (FR-167). The public snapshot (FR-166,
// FR-194) renders the same screens without the assistant, the stream and every control.
import {useEffect,useState,type ReactNode} from 'react'
import {oneProject,readOnly,useResource,watch} from './data'
import {Activity,Lines,Proposals,rowsOf} from './Overview'
import {Dialogs} from './Dialogs'
import {DraftList,DraftPage} from './Draft'
import {Inbox} from './Inbox'
import {Intent} from './Intent'
import {Plans} from './Plans'
import {Project,Projects} from './Project'
import {SessionPanel} from './Session'
import {Work} from './Work'
import {Assistant} from './Assistant'
import {link,parse,screens,type Route} from './route'
import {Refresh,Resource,either,ready,when} from './shared'

export function View({route,revision}:{route:Route, revision:number}) {
  const {screen,project,query} = route
  const portfolio = useResource('portfolio', oneProject() ? undefined : 'portfolio' + query, revision)
  const overview = useResource('overview', 'overview' + query, revision)
  const proposals = useResource('proposals', 'proposals' + query, revision)
  const rows = rowsOf({portfolio,overview})
  const derived = portfolio.state === 'ready' ? portfolio.derived : overview.state === 'ready' ? overview.derived : undefined
  const inScope = rows?.filter(row => !project || row.project.id === project).map(row => row.project.id) ?? []
  const each = (draw:(id:string) => ReactNode) => <Resource of={either(portfolio,overview)} title="Projects">{() => inScope.length ? inScope.map(draw) :
    <p className="dim">{project ? 'Project ' + project + ' is not in the portfolio.' : 'No projects available.'}</p>}</Resource>
  if (!Object.hasOwn(screens,screen) && !['project','intent','session'].includes(screen))
    return <p>Page not available. <a href="#/">Open the overview</a></p>
  if (screen === 'intent' && readOnly) return <p className="dim">The public view holds no intent: nothing is written from it (FR-194).</p>
  return <Dialogs key={[screen,project,route.task].join('/')}>
    {(derived?.stale || derived?.partial?.length) ?
      <p className="attention">▲ {derived.stale && 'Stale · '}Partial information · {derived.partial?.join(', ')}{!readOnly && ' · Refresh to retry.'}</p> : null}
    <div className={screen === 'mission' ? 'grid' : ''}>
      {['mission','decisions'].includes(screen) && <Inbox project={project} query={query} revision={revision}/>}
      {screen === 'mission' && !readOnly && <Proposals data={ready(proposals)} project={project}/>}
      {screen === 'decisions' && each(id => <Plans key={id} id={id} query={query} revision={revision} audit/>)}
      {screen === 'drafts' && (project && route.task ? <DraftPage project={project} task={route.task} query={query} revision={revision}/> :
        each(id => <DraftList key={id} project={id} query={query} revision={revision}/>))}
      {screen === 'plans' && each(id => <Plans key={id} id={id} query={query} revision={revision}/>)}
      {['mission','costs','evidence'].includes(screen) && <Lines {...{portfolio,overview,screen,project,query,revision}}/>}
      {screen === 'projects' && <Projects query={query} revision={revision}/>}
      {screen === 'project' && project && <Project id={project} query={query} revision={revision} task={route.task} run={route.run}/>}
      {screen === 'intent' && project && <Intent project={project} query={query} revision={revision} task={route.task}/>}
      {screen === 'session' && project && <SessionPanel project={project} query={query} revision={revision}/>}
      {['mission','activity'].includes(screen) && <Activity {...{portfolio,overview,project}}/>}
      {['workflows','agents'].includes(screen) && each(id => <Work key={id} id={id} agents={screen === 'agents'} query={query} revision={revision} task={route.task}/>)}
    </div>
    <footer><code>Source · {derived?.source ?? 'not available'} · Updated {derived?.at ? when(derived.at) : 'not available'}</code></footer>
  </Dialogs>
}

export function App() {
  const [hash,navigate] = useState(location.hash)
  const [revision,update] = useState(0)
  const [connection,status] = useState(readOnly ? 'Public snapshot · read-only' : 'Connecting…')
  const [light,theme] = useState(false)
  const route = parse(hash)
  const portfolio = useResource('portfolio', oneProject() ? undefined : 'portfolio' + route.query, revision)
  const overview = useResource('overview', oneProject() ? 'overview' + route.query : undefined, revision)
  const refresh = () => update(value => value + 1)
  useEffect(() => {
    const changed = () => {navigate(location.hash); window.scrollTo(0,0)}
    window.addEventListener('hashchange',changed)
    return () => window.removeEventListener('hashchange',changed)
  },[])
  useEffect(() => readOnly ? undefined : watch(refresh,status),[])
  const title = route.screen === 'project' ? 'Project ' + route.project : route.screen === 'intent' ? 'Intent' : route.screen === 'session' ? 'Session' :
    route.screen === 'drafts' && route.task ? 'Draft ' + route.task : screens[route.screen] ?? 'Page not available'
  return <Refresh value={refresh}>
    <header><b><code>▰▰</code> Factory</b><span className={readOnly ? 'dim' : 'ok'}>● {readOnly ? 'Public snapshot' : 'Live'}</span>
      {!readOnly && <button type="button" onClick={() => {document.documentElement.dataset.theme = light ? 'dark' : 'light'; theme(!light)}}>
        {light ? 'Dark' : 'Light'} theme</button>}
    </header>
    <div className="layout"><nav aria-label="Factory">
      {Object.entries(screens).map(([key,name],index) =>
        <a key={key} href={link({screen:key, project:key === 'projects' ? undefined : route.project, query:route.query})} aria-current={key === route.screen ? 'page' : undefined}>
          <code>{String(index + 1).padStart(2,'0')}</code> {name}</a>)}
      {route.project && !readOnly && <a className="primary" href={link({screen:'intent', project:route.project, query:route.query})}>＋ New intent</a>}
      {!readOnly && <Assistant/>}
    </nav>
    <main>
      <div className="row"><label className="switcher">Factory /
        <select aria-label="Project" value={route.project ?? ''} onChange={event => {
          location.hash = event.target.value ? link({screen:'project', project:event.target.value, query:route.query}) : link({screen:'mission', query:route.query})
        }}>
          <option value="">All projects</option>
          {rowsOf({portfolio,overview})?.map(({project}) => <option key={project.id}>{project.id}</option>)}
        </select></label>
        <span role="status">{connection} {!readOnly && <button type="button" onClick={refresh}>Refresh</button>}</span></div>
      <h1>{title}</h1>
      <View route={route} revision={revision}/>
    </main></div>
  </Refresh>
}
