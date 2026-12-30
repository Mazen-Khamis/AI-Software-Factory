// The navigation as one table (design concept V7, docs/design/concept-v7.html): the screens there are, the screens of the
// function map (docs/design/function-map.md) that have no source yet, and the sections that hold both. A screen without a source
// names its row of the map word for word (section, screen, function), the RC and the proposed ADR that decide it and the package that builds it.
import type {Drawing} from './Icon'

export const screens:Record<string,string> = {
  mission:'Overview', projects:'Projects', decisions:'Decisions', drafts:'Drafts', plans:'Plans', engineering:'Engineering', traceability:'Traceability', graph:'Graph', workflows:'Workflows',
  evidence:'Evidence', activity:'Activity', agents:'Agents', costs:'Costs'
}

export type Unbuilt = {name:string, icon:Drawing, source:[section:string, screen:string, shows:string], decision?:string, adr?:string, builtBy?:string}
export const unbuilt:Record<string,Unbuilt> = {
  'general-manager':{name:'General Manager', icon:'chat', decision:'RC-P1', adr:'ADR-0027', builtBy:'D10',
    source:['3.2', 'General Manager', 'Prepares actions (start a plan, raise a budget, create a project, add a role); you authorize them in the signing dialog']},
  'quick-tasks':{name:'Quick Tasks', icon:'quick', source:['3.2', 'Quick Tasks', 'Capture without a project, promote to a project']},
  operations:{name:'Live Operations', icon:'activity', builtBy:'D5',
    source:['3.2', 'Live Operations', 'Jobs at work, what waits, plans with budget bars, recent stops with reason, CI activity']},
  verification:{name:'Verification Center', icon:'evidence', builtBy:'D6',
    source:['3.3', 'Verification Center', 'Release gates per requirement from the records; evidence list; check it yourself']},
  're-verify':{name:'Re-verify in CI', icon:'repeat', decision:'RC-P4', builtBy:'D6', source:['3.3', 'Verification Center', 'Re-verify in CI from the browser']},
  releases:{name:'Tasks & Releases', icon:'board', builtBy:'D5', source:['3.3', 'Tasks & Releases', 'Board with columns = record states, no drag and drop']},
  team:{name:'Team & Agents', icon:'registry', builtBy:'D8', source:['3.3', 'Team & Agents', 'The roles of this project with runs and cost']},
  flow:{name:'Execution Flow', icon:'workflows', builtBy:'D8', source:['3.3', 'Execution Flow', 'Handoffs read from the records, with time and cost']},
  'manager-chat':{name:'Manager Chat', icon:'chat', decision:'RC-P1', adr:'ADR-0027', builtBy:'D10', source:['3.3', 'Manager Chat', 'Full conversation with the General Manager in a project']},
  architecture:{name:'Architecture', icon:'layers', source:['3.3', 'Architecture', 'As-Is, Next and Target layers']},
  repositories:{name:'Repositories', icon:'projects', builtBy:'D7', source:['3.3', 'Repositories', 'Repository, records branch, task branches, files']},
  knowledge:{name:'Knowledge & Memory', icon:'book', source:['3.3', 'Knowledge & Memory', 'Project notes']},
  settings:{name:'Project Settings', icon:'settings', builtBy:'D7', source:['3.3', 'Project Settings', 'Name, state, budget, confidentiality, project policy']},
  registry:{name:'Agent Registry', icon:'registry', decision:'RC-P2', adr:'ADR-0026', builtBy:'D8', source:['3.2', 'Agent Registry', 'Add a role, change the model of a role (signed)']},
  shared:{name:'Shared Knowledge', icon:'book', source:['3.2', 'Shared Knowledge', 'Notes across projects']},
  analytics:{name:'Analytics & Experiments', icon:'chart', builtBy:'D7', source:['3.2', 'Analytics & Experiments', 'Costs across the factory, per role and task']},
  connections:{name:'Infrastructure, Connections', icon:'link', builtBy:'D7',
    source:['3.2', 'Infrastructure, Connections', 'Integrations (GitHub, Anthropic connected; others planned), policy table, session']}
}

// A section of the navigation is one entry; its screens are the strip below the title. The order here is the order there.
export type Section = {name:string, icon:Drawing, screens:string[]}
const OPERATIONS = ['operations','plans','workflows','activity','evidence','costs']
export const WORKSPACE:Section[] = [
  {name:'Overview', icon:'overview', screens:['mission','projects','quick-tasks']},
  {name:'General Manager', icon:'chat', screens:['general-manager']},
  {name:'Operations', icon:'activity', screens:[...OPERATIONS,'analytics']},
  {name:'Inbox', icon:'decisions', screens:['decisions','drafts']},
  {name:'Agents', icon:'agents', screens:['agents','registry','shared']},
  {name:'Settings', icon:'settings', screens:['connections']}
]
export const PROJECT:Section[] = [
  {name:'Overview', icon:'overview', screens:['project','session','manager-chat']},
  {name:'Engineering', icon:'engineering', screens:['engineering','traceability','graph','drafts','intent','verification','re-verify','architecture','repositories','knowledge']},
  {name:'Operations', icon:'activity', screens:[...OPERATIONS,'agents','team','flow','releases']},
  {name:'Decisions', icon:'decisions', screens:['decisions']},
  {name:'Settings', icon:'settings', screens:['settings']}
]
export const sectionsOf = (project?:string) => project ? PROJECT : WORKSPACE
const NAMES:Record<string,string> = {project:'Overview', session:'Session', intent:'Intent'}
export const nameOf = (screen:string, project?:string):string|undefined =>
  screen === 'decisions' && !project ? 'Inbox' : NAMES[screen] ?? screens[screen] ?? unbuilt[screen]?.name
