// The shell: the navigation, the strip of the section, the screen the address names (FR-167). The public snapshot (FR-166,
// FR-194) renders the same screens without the assistant, the stream and every control.
import {QueryClientProvider} from '@tanstack/react-query'
import {useEffect,useRef,useState,type ReactNode} from 'react'
import {HashRouter,useLocation} from 'react-router'
import {newCache,oneProject,readOnly,useResource,watch} from './data'
import {Activity,Lines,rowsOf} from './Overview'
import {Board} from './Board'
import {Dialogs} from './Dialogs'
import {DraftList,DraftPage} from './Draft'
import {Engineering} from './Engineering'
import {GeneralManager} from './GeneralManager'
import {GraphScreen} from './Graph'
import {Inbox} from './Inbox'
import {Intent} from './Intent'
import {Network} from './Network'
import {NewProject} from './NewProject'
import {Operations} from './Operations'
import {Plans} from './Plans'
import {Project,Projects} from './Project'
import {Registry} from './Registry'
import {SessionPanel} from './Session'
import {Settings} from './Settings'
import {Signatures} from './Signatures'
import {Traceability} from './Traceability'
import {Work} from './Work'
import {Workspace} from './Workspace'
import {Assistant} from './Assistant'
import {Availability,ShowPlanned,sourceOf,useShowPlanned} from './Availability'
import {nameOf,projectName,screens,unbuilt} from './navigation'
import {link,parse,type Route} from './route'
import {Navigation,Screens,StatusBar,TopBar} from './Shell'
import {UnbuiltScreen} from './Unbuilt'
import {Resource,either,ready,useRefresh,when} from './shared'

export function View({route}:{route:Route}) {
  const {screen,project,query} = route
  const planned = useShowPlanned()
  const portfolio = useResource('portfolio', oneProject() ? undefined : 'portfolio' + query)
  const overview = useResource('overview', 'overview' + query)
  const proposals = useResource('proposals', 'proposals' + query)
  const rows = rowsOf({portfolio,overview})
  const derived = portfolio.state === 'ready' ? portfolio.derived : overview.state === 'ready' ? overview.derived : undefined
  const inScope = rows?.filter(row => !project || row.project.id === project).map(row => row.project.id) ?? []
  const each = (draw:(id:string) => ReactNode) => <Resource of={either(portfolio,overview)} title="Projects">{() => inScope.length ? inScope.map(draw) :
    <p className="dim">{project ? 'Project ' + project + ' is not in the portfolio.' : 'No projects available.'}</p>}</Resource>
  if (planned && Object.hasOwn(unbuilt,screen)) return <UnbuiltScreen screen={screen}/>
  if (!Object.hasOwn(screens,screen) && !['project','intent','session'].includes(screen))
    return <p>Page not available. <a href="#/">Open the overview</a></p>
  if (screen === 'intent' && readOnly) return <p><Availability state="restricted" text="write access"/> · The public view holds no intent: nothing is written from it (FR-194).</p>
  return <Dialogs key={[screen,project,route.task].join('/')}>
    {(derived?.stale || derived?.partial?.length) ?
      <p className="attention">▲ {derived.stale && 'Stale · '}Partial information · {derived.partial?.join(', ')}{!readOnly && ' · Refresh to retry.'}</p> : null}
    <div>
      {screen === 'mission' && <Workspace {...{portfolio,overview,proposals,query}} projects={inScope}/>}
      {screen === 'general-manager' && <GeneralManager query={query}/>}
      {screen === 'new-project' && <NewProject key={JSON.stringify(route.inputs)} inputs={route.inputs}/>}
      {screen === 'registry' && <Registry agent={route.agent} query={query}/>}
      {screen === 'connections' && <Settings query={query}/>}
      {screen === 'network' && <Network project={project} query={query}/>}
      {screen === 'decisions' && <Inbox project={project} query={query}/>}
      {screen === 'decisions' && <Signatures projects={inScope} query={query} source={sourceOf(either(portfolio,overview))}/>}
      {screen === 'decisions' && each(id => <Plans key={id} id={id} query={query} audit/>)}
      {screen === 'drafts' && (project && route.task ? <DraftPage project={project} task={route.task} query={query}/> :
        each(id => <DraftList key={id} project={id} query={query}/>))}
      {screen === 'plans' && each(id => <Plans key={id} id={id} query={query} plan={route.plan}/>)}
      {screen === 'operations' && each(id => <Operations key={id} project={id} query={query} named={inScope.length > 1}/>)}
      {screen === 'releases' && <Board project={project} query={query}/>}
      {screen === 'engineering' && <Engineering project={project} query={query} task={route.task}/>}
      {screen === 'traceability' && <Traceability project={project} query={query}/>}
      {screen === 'graph' && <GraphScreen project={project} query={query} task={route.task}/>}
      {['costs','evidence'].includes(screen) && <Lines {...{portfolio,overview,screen,project}}/>}
      {screen === 'projects' && <Projects query={query}/>}
      {screen === 'project' && project && <Project id={project} query={query} task={route.task} run={route.run}/>}
      {screen === 'intent' && project && <Intent project={project} query={query} task={route.task}/>}
      {screen === 'session' && project && <SessionPanel project={project} query={query}/>}
      {screen === 'activity' && <Activity {...{portfolio,overview,project}}/>}
      {['workflows','agents'].includes(screen) && each(id => <Work key={id} id={id} agents={screen === 'agents'} query={query} task={route.task}/>)}
    </div>
    <footer><code>Source · {derived?.source ?? 'not available'} · Updated {derived?.at ? when(derived.at) : 'not available'}</code></footer>
  </Dialogs>
}

const titleOf = ({screen,project,task,agent}:Route, named:(id:string) => string) => screen === 'project' ? 'Project ' + named(project!) :
  screen === 'drafts' && task ? 'Draft ' + task : screen === 'registry' && agent ? 'Agent ' + agent : nameOf(screen,project) ?? 'Page not available'

// The address is a hash (FR-167): the same page opens from this server and, as the public export, from a folder.
export function App() {
  const [cache] = useState(newCache)
  return <QueryClientProvider client={cache}><HashRouter><Shell/></HashRouter></QueryClientProvider>
}

function Shell() {
  const {pathname,search} = useLocation()
  const refresh = useRefresh()
  const [connection,status] = useState(readOnly ? 'Public snapshot · read-only' : 'Connecting…')
  const [light,theme] = useState(false)
  const [asking,ask] = useState(false)
  const [planned,showPlanned] = useState(!readOnly)
  const main = useRef<HTMLElement>(null)
  const route = parse(pathname + search)
  const portfolio = useResource('portfolio', oneProject() ? undefined : 'portfolio' + route.query)
  const overview = useResource('overview', oneProject() ? 'overview' + route.query : undefined)
  const rows = ready(portfolio)?.projects, listed = rowsOf({portfolio,overview})
  const named = (id:string) => projectName(listed?.find(row => row.project.id === id)?.project ?? {id})
  useEffect(() => { window.scrollTo(0,0) },[pathname])       // a browser may answer with a promise, which is no clean-up
  useEffect(() => readOnly ? undefined : watch(refresh,status),[refresh])
  const title = titleOf(route,named)
  return <ShowPlanned value={planned}><div className="shell">
    <a className="skip" href="#content" onClick={event => { event.preventDefault(); main.current?.focus() }}>Skip to the content</a>
    <Navigation {...{route,rows,named}} projects={listed?.map(row => row.project.id)} source={sourceOf(oneProject() ? overview : portfolio)}/>
    <div className="root">
      <TopBar {...{route,title,named}}>{!readOnly && <>
        <button type="button" onClick={refresh}>Refresh</button>
        <button type="button" onClick={() => {document.documentElement.dataset.theme = light ? 'dark' : 'light'; theme(!light)}}>{light ? 'Dark' : 'Light'} theme</button>
        <button type="button" aria-expanded={asking} aria-controls="assistant" onClick={() => ask(!asking)}>Ask the assistant</button>
        <a className="button" href={link({screen:'general-manager', query:route.query})}>Ask General Manager</a>
        <a className="primary" href={link({screen:'new-project', query:route.query})}>+ New project</a></>}
      </TopBar>
      <div className="canvas">
        <main ref={main} tabIndex={-1}>
          <div className="title"><h1>{title}</h1>
            {route.project && !readOnly && <a className="button" href={link({screen:'intent', project:route.project, query:route.query})}>＋ New intent</a>}</div>
          <Screens route={route}/>
          <View route={route}/>
        </main>
        {!readOnly && <aside id="assistant" className="dock" aria-label="Assistant" hidden={!asking}><Assistant/></aside>}
      </div>
      <StatusBar {...{route,rows,connection,planned,showPlanned}}/>
    </div>
  </div></ShowPlanned>
}
