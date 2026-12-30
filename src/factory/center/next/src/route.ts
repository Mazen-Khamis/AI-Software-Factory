// The address of what is shown (FR-167): "#/projects/<id>/<screen>/tasks/<TASK>/runs/<RUN>?case=…". Nothing of the core lives here.
import {readOnly} from './data'
import {screens,unbuilt} from './navigation'

const PROJECT_SCREENS = ['intent','session']                   // screens that exist for one project only
const MOVED:Record<string,string> = {inbox:'decisions', 'live-operations':'operations'}      // an address of before, or the word of the concept
const KEYS:Record<string,'task'|'run'|'plan'> = {tasks:'task', runs:'run', plans:'plan'}

export type Route = {screen:string, project?:string, task?:string, run?:string, plan?:string, query:string}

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
  if (Object.hasOwn(screens,parts[at]) || (!readOnly && Object.hasOwn(unbuilt,parts[at])) || (route.project && PROJECT_SCREENS.includes(parts[at]))) route.screen = parts[at++]
  for (; at < parts.length; at += 2) {
    if (!KEYS[parts[at]] || !parts[at + 1]) return {screen:'unknown', query:''}
    route[KEYS[parts[at]]] = parts[at + 1]
  }
  return route
}

export function link(route:Partial<Route>, change:Partial<Route> = {}) {
  const to = {...route, ...change}
  let path = to.project ? 'projects/' + encodeURIComponent(to.project) + '/' : ''
  if (to.screen && to.screen !== 'mission' && to.screen !== 'project' && !(to.screen === 'projects' && to.project)) path += to.screen + '/'
  for (const [word,key] of Object.entries(KEYS)) if (to[key]) path += word + '/' + encodeURIComponent(to[key]) + '/'
  return '#/' + path.replace(/\/$/,'') + (to.query ?? '')
}
