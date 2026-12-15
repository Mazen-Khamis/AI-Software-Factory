import {useEffect,useState} from 'react'
import {readFactory,watch,type Picture} from './data'
import {Queue,Lines,Activity,Proposals} from './Overview'
import {Work} from './Work'
import {Plans} from './Plans'
import {Assistant} from './Assistant'
import {Studio} from './Studio'
import overview from '../../../../../docs/03-architecture/spec/command-center/fixtures/overview.warning.json'
import inbox from '../../../../../docs/03-architecture/spec/command-center/fixtures/inbox.normal.json'
import proposals from '../../../../../docs/03-architecture/spec/command-center/fixtures/proposals.normal.json'

export const screens:Record<string,string> = {
  mission:'Overview', projects:'Projects', workflows:'Workflows', plans:'Plans', decisions:'Decisions',
  evidence:'Evidence', activity:'Activity', agents:'Agents', costs:'Costs'
}
export const sample = {overview,inbox:inbox.data,portfolio:undefined,proposals:proposals.data,derived:overview.derived} as unknown as Picture

export function View({screen,picture,preview,project,query,revision,error}:{
  screen:string, picture?:Picture, preview:boolean, project?:string, query:string, revision:number, error?:string
}) {
  if (error) return <p role="alert">Could not load the factory. {error} Check the server and refresh.</p>
  if (!picture) return <p role="status">Loading projects…</p>
  const partial = picture.derived?.partial
  const rows = picture.portfolio?.projects ?? picture.overview?.data.projects
  const items = picture.portfolio?.inbox ?? picture.inbox?.items
  const work = screen === 'agents' || screen === 'workflows' || (!!project && !['plans','decisions'].includes(screen))
  const inScope = rows?.filter(row => !project || row.project.id === project) ?? []
  return <>
    {(picture.derived?.stale || partial?.length || picture.portfolio?.errors.length) ?
      <p className="yellow">▲ {picture.derived?.stale && 'Stale · '}Partial information · {partial?.join(', ')} · Refresh to retry.</p> : null}
    <div className={screen === 'mission' ? 'grid' : ''}>
      {['mission','decisions'].includes(screen) && <Queue items={items} preview={preview}
        count={picture.portfolio?.totals.waiting ?? picture.inbox?.count}/>}
      {screen === 'mission' && <Proposals data={picture.proposals} project={project}/>}
      {screen === 'decisions' && inScope.map(row =>
        <Plans key={row.project.id + query} id={row.project.id} preview={preview} query={query} revision={revision} audit/>)}
      {screen === 'plans' && (inScope.length ? inScope.map(row =>
        <Plans key={row.project.id + query} id={row.project.id} preview={preview} query={query} revision={revision}/>) :
        <p>No projects available.</p>)}
      {['mission','projects','costs','evidence'].includes(screen) && !project &&
        <Lines picture={picture} screen={screen}/>}
      {['mission','activity'].includes(screen) && <Activity picture={picture}/>}
      {work && (rows?.length ? rows.filter(row => !project || row.project.id === project).map(row =>
        <Work key={row.project.id + query} id={row.project.id} agents={screen === 'agents'}
          preview={preview} query={query} revision={revision}/>) : <p>No projects available.</p>)}
      {project && !rows?.some(row => row.project.id === project) && <p>Project not available</p>}
    </div>
  </>
}

export function App({preview}:{preview:boolean}) {
  const [hash,navigate] = useState(location.hash)
  const [picture,set] = useState<Picture|undefined>(preview ? sample : undefined)
  const [error,fail] = useState<string>()
  const [revision,update] = useState(0)
  const [connection,status] = useState('Connecting…')
  const [light,theme] = useState(false)
  const [progress,track] = useState('')
  const projects = picture?.portfolio?.projects ?? picture?.overview?.data.projects
  const [path,search] = hash.slice(2).split('?')
  const [first,id,sub] = path.split('/')
  const project = first === 'projects' ? id : undefined
  const route = (project && sub ? sub : first) || 'mission'
  const screen = route === 'inbox' ? 'decisions' : route
  const test = new URLSearchParams(search ?? location.search).get('case')
  const query = test ? '?case=' + encodeURIComponent(test) : ''
  const refresh = () => update(value => value + 1)

  useEffect(() => {
    const changed = () => {navigate(location.hash); window.scrollTo(0,0)}
    window.addEventListener('hashchange',changed)
    return () => window.removeEventListener('hashchange',changed)
  },[])
  useEffect(() => preview ? undefined : watch(refresh,status),[preview])
  useEffect(() => {
    if (preview) return
    const controller = new AbortController()
    readFactory(query,controller.signal).then(result => {
      if (!controller.signal.aborted) {set(result); fail(undefined)}
    }).catch(problem => { if (!controller.signal.aborted) fail(problem.message) })
    return () => controller.abort()
  },[preview,revision,query])
  const mode = preview ? 'Preview: simulated data' : picture?.derived?.source === 'mock' ? 'Live · mock server' : 'Live'
  return <>
    <header><b><code>▰▰</code> Factory</b><span className={preview ? 'yellow' : 'green'}>● {mode}</span>
      <a href={'?mode=' + (preview ? 'live' : 'preview') + hash}>Switch to {preview ? 'live' : 'preview'}</a>
      <button onClick={() => {document.documentElement.dataset.theme = light ? 'dark' : 'light'; theme(!light)}}>
        {light ? 'Dark' : 'Light'} theme</button>
    </header>
    <div className="layout"><nav aria-label="Factory">
      {Object.entries(screens).map(([key,title],index) =>
        <a key={key} href={'#/' + key + query} aria-current={key === screen ? 'page' : undefined}>
          <code>0{index+1}</code> {title}</a>)}
      <a className="primary" href="#/new">＋ Start work</a>
      <Assistant preview={preview}/>
    </nav>
    <main>
      <div className="row"><label className="switcher">Factory /
        <select aria-label="Project" value={project ?? ''} onChange={event => {
          location.hash = event.target.value ? '#/projects/' + event.target.value : '#/mission'
        }}>
          <option value="">All projects</option>
          {projects?.map(({project}) => <option key={project.id}>{project.id}</option>)}
        </select></label>
        {!preview && <span role="status">{connection} <button onClick={refresh}>Refresh</button></span>}</div>
      <h1>{screen === 'new' ? 'Start work' : Object.hasOwn(screens,screen) ? screens[screen] : 'Page not available'}</h1>
      {preview && progress && screen !== 'new' &&
        <p><a href="#/new">trusscalc · TASK-0004 · {progress} →</a></p>}
      <div hidden={screen !== 'new'}><Studio preview={preview} track={track}/></div>
      {!preview && screen === 'new' && picture && <Activity picture={picture}/>}
      {screen === 'new' && error && <p role="alert">Live results not available. Check the server and refresh.</p>}
      {Object.hasOwn(screens,screen) && <View {...{screen,picture,preview,project,query,revision,error}}/>}
      <footer><code>Source · {preview ? 'simulated' : picture?.derived?.source ?? 'not available'} ·
        Updated {picture?.derived?.at ?? 'not available'}</code></footer>
    </main></div>
  </>
}
