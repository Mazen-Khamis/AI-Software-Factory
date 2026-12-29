// The navigation as one table: the screens there are, and the screens of the function map (docs/design/function-map.md) that
// have no source yet. Each of these names its row there word for word: section, screen, function; and the RC that decides it.
import type {Drawing} from './Icon'

export const screens:Record<string,string> = {
  mission:'Overview', projects:'Projects', decisions:'Decisions', drafts:'Drafts', plans:'Plans', workflows:'Workflows',
  evidence:'Evidence', activity:'Activity', agents:'Agents', costs:'Costs'
}

export type Unbuilt = {name:string, icon:Drawing, source:[section:string, screen:string, shows:string], decision?:string}
export const unbuilt:Record<string,Unbuilt> = {
  'general-manager':{name:'General Manager', icon:'chat', decision:'RC-P1',
    source:['3.2', 'General Manager', 'Prepares actions (start a plan, raise a budget, create a project, add a role); you authorize them in the signing dialog']},
  'quick-tasks':{name:'Quick Tasks', icon:'quick', source:['3.2', 'Quick Tasks', 'Capture without a project, promote to a project']},
  'live-operations':{name:'Live Operations', icon:'activity',
    source:['3.2', 'Live Operations', 'Jobs at work, what waits, plans with budget bars, recent stops with reason, CI activity']},
  engineering:{name:'Engineering', icon:'blocks',
    source:['3.3', 'Engineering', 'Lifecycle chain with 9 links: intent, requirement, plan, code, tests, results, review, approval, merge']},
  verification:{name:'Verification Center', icon:'evidence',
    source:['3.3', 'Verification Center', 'Release gates per requirement from the records; evidence list; check it yourself']},
  're-verify':{name:'Re-verify in CI', icon:'repeat', decision:'RC-P4', source:['3.3', 'Verification Center', 'Re-verify in CI from the browser']},
  releases:{name:'Tasks & Releases', icon:'board', source:['3.3', 'Tasks & Releases', 'Board with columns = record states, no drag and drop']},
  team:{name:'Team & Agents', icon:'registry', source:['3.3', 'Team & Agents', 'The roles of this project with runs and cost']},
  flow:{name:'Execution Flow', icon:'workflows', source:['3.3', 'Execution Flow', 'Handoffs read from the records, with time and cost']},
  'manager-chat':{name:'Manager Chat', icon:'chat', decision:'RC-P1', source:['3.3', 'Manager Chat', 'Full conversation with the General Manager in a project']},
  architecture:{name:'Architecture', icon:'layers', source:['3.3', 'Architecture', 'As-Is, Next and Target layers']},
  repositories:{name:'Repositories', icon:'projects', source:['3.3', 'Repositories', 'Repository, records branch, task branches, files']},
  knowledge:{name:'Knowledge & Memory', icon:'book', source:['3.3', 'Knowledge & Memory', 'Project notes']},
  settings:{name:'Project Settings', icon:'settings', source:['3.3', 'Project Settings', 'Name, state, budget, confidentiality, project policy']},
  registry:{name:'Agent Registry', icon:'registry', decision:'RC-P2', source:['3.2', 'Agent Registry', 'Add a role, change the model of a role (signed)']},
  shared:{name:'Shared Knowledge', icon:'book', source:['3.2', 'Shared Knowledge', 'Notes across projects']},
  analytics:{name:'Analytics & Experiments', icon:'chart', source:['3.2', 'Analytics & Experiments', 'Costs across the factory, per role and task']},
  connections:{name:'Infrastructure, Connections', icon:'link',
    source:['3.2', 'Infrastructure, Connections', 'Integrations (GitHub, Anthropic connected; others planned), policy table, session']}
}

// The groups of the navigation, in the order of the reference. The second one belongs to the chosen project, or to all.
export const WORKSPACE = {built:['mission','projects'], unbuilt:['general-manager','quick-tasks','live-operations']}
export const SCOPE = {built:['decisions','drafts','plans','workflows','evidence','activity','agents','costs'],
  unbuilt:['engineering','verification','re-verify','releases','team','flow','manager-chat','architecture','repositories','knowledge','settings']}
export const TOOLS = {built:[], unbuilt:['registry','shared','analytics','connections']}
