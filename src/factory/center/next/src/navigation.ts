// The navigation as one table (FR-160): the screens there are, the screens of the
// function map (docs/design/function-map.md) that have no source yet, and the sections that hold both. A screen without a source
// names its row of the map word for word (section, screen, function), the RC that decides it and the package that builds it.
import type {Drawing} from './Icon'

export const screens:Record<string,string> = {
  mission:'Overview', projects:'Projects', 'new-project':'New project', 'general-manager':'General Manager', registry:'Agent Registry', connections:'Settings', network:'Network', decisions:'Decisions', drafts:'Drafts', plans:'Plans', engineering:'Engineering', traceability:'Traceability', graph:'Graph', operations:'Live Operations', releases:'Tasks & Releases', workflows:'Workflows',
  evidence:'Evidence', activity:'Activity', agents:'Agents', costs:'Costs'
}
// The owner's own screens: a public export has no address of one (FR-166).
export const OWN = ['general-manager','new-project','registry','connections']

export type Unbuilt = {name:string, icon:Drawing, source:[section:string, screen:string, shows:string], decision?:string, builtBy?:string}
export const unbuilt:Record<string,Unbuilt> = {
  'quick-tasks':{name:'Quick Tasks', icon:'quick', source:['3.2', 'Quick Tasks', 'Capture without a project, promote to a project']},
  verification:{name:'Verification Center', icon:'evidence', builtBy:'D6',
    source:['3.3', 'Verification Center', 'Release gates per requirement from the records; evidence list; check it yourself']},
  're-verify':{name:'Re-verify in CI', icon:'repeat', decision:'RC-P4', builtBy:'D6', source:['3.3', 'Verification Center', 'Re-verify in CI from the browser']},
  team:{name:'Team & Agents', icon:'registry', builtBy:'D8', source:['3.3', 'Team & Agents', 'The roles of this project with runs and cost']},
  flow:{name:'Execution Flow', icon:'workflows', builtBy:'D8', source:['3.3', 'Execution Flow', 'Handoffs read from the records, with time and cost']},
  architecture:{name:'Architecture', icon:'layers', source:['3.3', 'Architecture', 'As-Is, Next and Target layers']},
  repositories:{name:'Repositories', icon:'projects', builtBy:'D7', source:['3.3', 'Repositories', 'Repository, records branch, task branches, files']},
  knowledge:{name:'Knowledge & Memory', icon:'book', source:['3.3', 'Knowledge & Memory', 'Project notes']},
  settings:{name:'Project Settings', icon:'settings', builtBy:'D7', source:['3.3', 'Project Settings', 'Name, state, budget, confidentiality, project policy']},
  shared:{name:'Shared Knowledge', icon:'book', source:['3.2', 'Shared Knowledge', 'Notes across projects']},
  analytics:{name:'Analytics & Experiments', icon:'chart', builtBy:'D7', source:['3.2', 'Analytics & Experiments', 'Costs across the factory, per role and task']}
}

// A section of the navigation is one entry; its screens are the strip below the title. The order here is the order there.
export type Section = {name:string, icon:Drawing, screens:string[]}
const OPERATIONS = ['operations','plans','workflows','activity','evidence','costs']
export const WORKSPACE:Section[] = [
  {name:'Overview', icon:'overview', screens:['mission','projects','new-project','quick-tasks']},
  {name:'General Manager', icon:'chat', screens:['general-manager']},
  {name:'Live Operations', icon:'activity', screens:[...OPERATIONS,'analytics']},
  {name:'Inbox', icon:'decisions', screens:['decisions','drafts']},
  {name:'Agent Registry', icon:'registry', screens:['registry','agents','shared']},
  {name:'Settings', icon:'settings', screens:['connections']}
]
export const PROJECT:Section[] = [
  {name:'Overview', icon:'overview', screens:['project','session','settings']},
  {name:'Engineering', icon:'engineering', screens:['engineering','network','traceability','graph','drafts','intent','verification','re-verify','architecture','repositories','knowledge']},
  {name:'Operations', icon:'activity', screens:[...OPERATIONS,'releases','agents','team','flow']},
  {name:'Decisions', icon:'decisions', screens:['decisions']}
]
export const sectionsOf = (project?:string) => project ? PROJECT : WORKSPACE
const NAMES:Record<string,string> = {project:'Overview', session:'Session', intent:'Intent'}
export const nameOf = (screen:string, project?:string):string|undefined =>
  screen === 'decisions' && !project ? 'Inbox' : NAMES[screen] ?? screens[screen] ?? unbuilt[screen]?.name

// The factory as a project of its own (FR-160) is planned: the core refuses the clone it runs from (`factory_itself`), and the owner
// keeps that (30 Dec 2026). It has no address, so it is never a link.
export const FACTORY_CORE = {name:'Factory Core', waits:'needs an owner decision to develop the factory with itself'}
// A project is called by its identifier. Only Memory.tsx still asks here; without that call this line can go.
export const projectName = ({id}:{id:string, repository?:string|null}) => id
