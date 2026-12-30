// The address of what is shown (FR-167): "#/projects/<id>/<screen>/tasks/<TASK>/runs/<RUN>?case=…"; a chosen node of the network,
// a view of a screen and an agent of the registry are "nodes/<ID>", "views/<VIEW>" and "agents/<KEY>". Nothing of the core lives here.
import {readOnly} from './data'
import {OWN,screens,unbuilt} from './navigation'

const PROJECT_SCREENS = ['project','intent','session']                   // screens that exist for one project only
const MOVED:Record<string,string> = {inbox:'decisions', 'live-operations':'operations', 'agent-registry':'registry', graph:'network', traceability:'network'}      // an address of before, or the word of the concept
const KEYS:Record<string,'task'|'run'|'plan'|'node'|'view'|'agent'> = {tasks:'task', runs:'run', plans:'plan', nodes:'node', views:'view', agents:'agent'}

// What a new project is asked for (FR-200): "#/new-project?name=…&confidentiality=…&description=…" opens the form with these values.
// They stay out of `query`, which goes on to every request and link.
// `prepared` names the prepared action they come from, only to show its reason and whether it is still open (FR-199).
const INPUTS = ['name','confidentiality','description','prepared'] as const
export type Inputs = Partial<Record<typeof INPUTS[number],string>>
export type Route = {screen:string, project?:string, task?:string, run?:string, plan?:string, node?:string, view?:string, agent?:string, inputs?:Inputs, query:string}

const exists = (screen:string, project?:string) => readOnly && OWN.includes(screen) ? false :
  Object.hasOwn(screens,screen) || (!readOnly && Object.hasOwn(unbuilt,screen)) || (!!project && PROJECT_SCREENS.includes(screen))

export function parse(hash:string):Route {
  const [path,query] = hash.replace(/^#\/?/,'').split('?')
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent)
  const route:Route = {screen:'mission', query:query ? '?' + query : ''}
  let at = 0
  if (parts[0] === 'projects') {
    route.screen = parts[1] ? 'project' : 'projects'
    if (parts[1]) route.project = parts[1]
    at = 2
  }
  if (Object.hasOwn(MOVED,parts[at])) parts[at] = MOVED[parts[at]]
  if (parts[at] === 'settings' && !route.project) parts[at] = 'connections'      // the settings of the workspace
  if (parts[at] === 'manager-chat') parts[at] = route.project ? 'project' : 'general-manager'      // a card of the project's overview
  if (exists(parts[at],route.project)) route.screen = parts[at++]
  if (route.screen === 'new-project') takeInputs(route)
  for (; at < parts.length; at += 2) {
    if (!KEYS[parts[at]] || !parts[at + 1]) return {screen:'unknown', query:''}
    route[KEYS[parts[at]]] = parts[at + 1]
  }
  return route
}

function takeInputs(route:Route) {
  const given = new URLSearchParams(route.query)
  route.inputs = Object.fromEntries(INPUTS.filter(name => given.has(name)).map(name => [name,given.get(name)!]))
  INPUTS.forEach(name => given.delete(name))
  route.query = given.size ? '?' + given : ''
}

export function link(route:Partial<Route>, change:Partial<Route> = {}) {
  const to = {...route, ...change}
  let path = to.project ? 'projects/' + encodeURIComponent(to.project) + '/' : ''
  if (to.screen && to.screen !== 'mission' && to.screen !== 'project' && !(to.screen === 'projects' && to.project)) path += to.screen + '/'
  for (const [word,key] of Object.entries(KEYS)) if (to[key]) path += word + '/' + encodeURIComponent(to[key]) + '/'
  const inputs = new URLSearchParams(to.inputs), query = to.query ?? ''
  return '#/' + path.replace(/\/$/,'') + query + (inputs.size ? (query ? '&' : '?') + inputs : '')
}
