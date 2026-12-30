// The public read-only view (FR-166, FR-194): the same screens from FACTORY_DATA, with no control, no token and no request.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {fixture,flush,render} from './harness'
import drafts from './test-fixtures/drafts.normal.json'
import questions from './test-fixtures/draft.questions.json'
import ready from './test-fixtures/draft.ready.json'

const snapshot = Object.fromEntries([['overview','overview.normal'], ['portfolio','portfolio.normal'], ['inbox','inbox.normal'], ['projects','projects.normal'],
  ['projects/trusscalc','project.warning'], ['projects/trusscalc/session','session.widened'], ['projects/trusscalc/plans','plans.normal'],
  ['projects/trusscalc/workflow','workflow.normal'], ['projects/trusscalc/lifecycle','lifecycle.normal'], ['projects/trusscalc/network','network.normal'], ['plans/PLN-20261213T100000Z-1a2b3c/live','plan-live.elsewhere']].map(([key,name]) => [key, fixture(name)]))
Object.assign(snapshot, {'projects/trusscalc/drafts':drafts, 'projects/trusscalc/drafts/TASK-0004':questions, 'projects/trusscalc/drafts/TASK-0003':ready})

async function open(hash:string) {
  vi.resetModules()
  window.FACTORY_READ_ONLY = true
  window.FACTORY_DATA = snapshot
  location.hash = hash
  const {App} = await import('./App')
  return render(<App/>)
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(() => { throw Error('the snapshot fetches nothing') }))
  vi.stubGlobal('EventSource', vi.fn(() => { throw Error('the snapshot opens no stream') }))
})
afterEach(() => { vi.unstubAllGlobals(); delete window.FACTORY_READ_ONLY; delete window.FACTORY_DATA; document.body.innerHTML = '' })

it.each(['#/', '#/decisions?case=normal', '#/projects/trusscalc', '#/projects/trusscalc/plans', '#/projects', '#/projects/trusscalc/intent',
  '#/drafts', '#/projects/trusscalc/drafts', '#/projects/trusscalc/drafts/tasks/TASK-0003', '#/projects/trusscalc/drafts/tasks/TASK-0004'])
('FR-166 FR-194 %s renders without a button, a form, a token or a request', async hash => {
  const page = await open(hash)
  await flush()
  expect(page.text().length).toBeGreaterThan(100)
  expect(page.container.querySelectorAll('button, form, textarea, input')).toHaveLength(0)
  expect(page.container.innerHTML).not.toContain('factory-token')
  expect(page.container.querySelector('.dock, .help')).toBeNull()
  expect(page.text()).not.toContain('Factory Core')
  expect(page.text()).not.toContain('Copy')
  expect(vi.mocked(fetch)).not.toHaveBeenCalled()
  expect(vi.mocked(EventSource)).not.toHaveBeenCalled()
  expect(page.text()).toContain('Public snapshot')
  page.unmount()
})

it('FR-194 the snapshot shows the session, the inbox and the plans of the open project, and a query string is dropped before the lookup', async () => {
  const page = await open('#/decisions?case=warning')
  expect(page.text()).toContain('TASK-0002')
  expect(page.text()).toContain('the verification passed; the change waits for approval')
  page.unmount()
  const plans = await open('#/projects/trusscalc/plans')
  expect(plans.text()).toContain('31 of 80 minutes')
  expect(plans.text()).toContain('▲ Waits for the approval of a change · waits for the owner')
  expect(plans.text()).toContain('Last activity · 2026-12-13 11:40')
  expect(plans.text()).not.toContain('process')                            // what a server runs is no fact of the project
  plans.unmount()
  const project = await open('#/projects/trusscalc')
  expect(project.text()).toContain('SES-20261220T070000Z-7a8b9c')
  project.unmount()
})

it('FR-194 a resource the snapshot does not hold is an empty state that says "not in this snapshot", never an error', async () => {
  const page = await open('#/projects/beamcheck/plans')
  expect(page.text()).toContain('not in this snapshot')
  expect(page.container.querySelector('[role=alert]')).toBeNull()
  page.unmount()
  const proposals = await open('#/')
  expect(proposals.text()).not.toContain('General Manager')
  proposals.unmount()
})

it('FR-194 F2 the snapshot shows a draft with its questions and answers, and no field to answer', async () => {
  const page = await open('#/projects/trusscalc/drafts/tasks/TASK-0004')
  expect(page.text()).toContain('A4, portrait.')
  expect(page.text()).toContain('Not answered yet.')
  page.unmount()
})

// #150 W10: what a visitor reads, on every screen and in every state: no command, no word of the owner's terminal, no path
// of a machine, no action offered. The fixtures hold commands and folders on purpose: here the page itself must not show them.
const HINTS = [/PLANNED|pending decision|show planned|RC-P\d/i, /[\ue000-\ue002]|refused|Works here now/, /\bfactory (serve|approve|plan|run|merge|decide|session|projects|gm|intent|reject|resume|verify)\b/, /terminal/i, /--[a-z]/,
  /[A-Z]:\\|\/(home|Users)\//, /\byour?\b/i, /\b(Act|Refresh|Register)\b/, /Write an intent|Answer every|read it$/]
const SCREENS = ['#/', '#/projects', '#/decisions', '#/drafts', '#/plans', '#/workflows', '#/evidence', '#/activity', '#/agents', '#/costs',
  '#/projects/trusscalc', '#/projects/trusscalc/session', '#/projects/trusscalc/intent', '#/projects/trusscalc/plans', '#/projects/trusscalc/workflows',
  '#/engineering', '#/projects/trusscalc/engineering', '#/projects/trusscalc/network', '#/projects/trusscalc/network/nodes/task.TASK-0001/views/impact',
  '#/decisions/views/history', '#/operations', '#/projects/trusscalc/operations',
  '#/projects/trusscalc/drafts', '#/projects/trusscalc/drafts/tasks/TASK-0003', '#/projects/trusscalc/drafts/tasks/TASK-0004',
  '#/projects/trusscalc/drafts/tasks/TASK-0008', '#/projects/trusscalc/drafts/tasks/TASK-0007', '#/unknown']
const cased = (cases:Record<string,string>) => Object.fromEntries(Object.entries({...snapshot,
  'projects/trusscalc/drafts/TASK-0008':fixture('draft.refused'), 'projects/trusscalc/drafts/TASK-0007':fixture('draft.approved')})
  .map(([key,held]) => [key, cases[held.resource] ? fixture(held.resource + '.' + cases[held.resource]) : held]))
// The chains as the export writes them: no link that is only planned, no planned part (src/factory/center/export.py).
const exported = fixture('lifecycle.warning')
exported.data.tasks.forEach((task:any) => { task.links = task.links.filter((one:any) => one.state !== 'planned').map((one:any) => ({...one, planned:[]})) })
const STATES:Record<string,Record<string,unknown>> = {
  normal:cased({}),
  'no session':cased({session:'empty'}),
  'every state of a plan':cased({plans:'states', lifecycle:'warning', inbox:'plans', 'plan-live':'failed'}),
  'chains as exported':{...cased({}), 'projects/trusscalc/lifecycle':exported},
  empty:cased({overview:'empty', inbox:'empty', projects:'empty', project:'empty', plans:'empty', lifecycle:'empty', network:'empty', workflow:'empty', session:'empty', drafts:'empty'}),
  'stale or partial':(({portfolio:_, ...rest}) => rest)(cased({overview:'partial', session:'empty'})),
  error:cased({overview:'error', inbox:'error', projects:'error', project:'error', plans:'error', lifecycle:'error', network:'error', workflow:'error', session:'error', portfolio:'error'}),
  'not in the snapshot':{}
}

it.each(Object.keys(STATES).flatMap(state => SCREENS.map(hash => [state,hash])))('#150 W10 FR-166 FR-194 %s, %s: nothing a visitor cannot use is shown', async (state,hash) => {
  const held = {...snapshot}
  Object.keys(snapshot).forEach(key => delete snapshot[key])
  Object.assign(snapshot, STATES[state])
  try {
    const page = await open(hash)
    await flush()
    const main = page.container.querySelector('main')!.textContent!
    for (const hint of HINTS) expect(main).not.toMatch(hint)
    expect(page.container.innerHTML).not.toMatch(HINTS[0])                  // nor in the navigation, the bars or an attribute
    expect(page.container.querySelectorAll('main button, main textarea, main input, main .command, a[href$="/intent"]')).toHaveLength(0)
    page.unmount()
  } finally {
    Object.keys(snapshot).forEach(key => delete snapshot[key])
    Object.assign(snapshot, held)
  }
})

it('FR-166 the public view offers no switch for planned screens and knows no address of one', async () => {
  const {unbuilt} = await import('./navigation')
  for (const key of Object.keys(unbuilt)) {
    const page = await open('#/projects/trusscalc/' + key)
    expect(page.container.querySelector('[role=switch]')).toBeNull()
    expect(page.container.querySelector('main')!.textContent).toContain('Page not available')
    expect(page.text(), key).not.toContain(unbuilt[key].name)
    page.unmount()
  }
})

it('FR-160 FR-166 the owner\'s own screens do not exist in the public view: no address, no entry, no memory, no manager', async () => {
  const {OWN} = await import('./navigation')
  for (const address of [...OWN,'settings','agent-registry','registry/agents/reviewer']) {
    const page = await open('#/' + address)
    expect(page.container.querySelector('main')!.textContent, address).toContain('Page not available')
    page.unmount()
  }
  for (const address of ['#/','#/projects/trusscalc']) {
    const page = await open(address)
    expect([...page.container.querySelectorAll('.side nav a')].map(node => node.textContent)).not.toContain('Settings')
    expect(page.text()).not.toMatch(/Memory|Manager|New project|Cost today|Requirementsnot/)
    page.unmount()
  }
})

it('FR-202 FR-166 the inspector of the public view shows what the network holds, draws nothing and asks for nothing', async () => {
  const page = await open('#/projects/trusscalc/network/nodes/task.TASK-0001/views/focus')
  const inspector = page.container.querySelector('.inspector')!.textContent!, node = fixture('network.normal').data.nodes.find((one:{id:string}) => one.id === 'task.TASK-0001')
  expect(inspector).toContain(node.title)
  expect(inspector).toContain('What it holds is not part of the public view.')
  expect(inspector).toContain('asks for REQ-0001')
  expect(page.container.querySelectorAll('.layers tr:has(td)')).toHaveLength(node.focus.length)
  expect(page.container.querySelectorAll('.drawing, main button')).toHaveLength(0)
  expect(vi.mocked(fetch)).not.toHaveBeenCalled()
  page.unmount()
})

it('FR-166 the public view says that it is restricted, naming only the missing authorisation', async () => {
  const page = await open('#/projects/trusscalc/intent')
  expect(page.container.querySelector('.status')!.textContent).toContain('◈ Restricted · needs write access')
  expect(page.container.querySelector('main')!.textContent).toContain('◈ Restricted · needs write access')
  page.unmount()
})

it('FR-166 FR-194 the public view shows the chains of its snapshot: who signed as the owner, no address of a draft', async () => {
  const page = await open('#/projects/trusscalc/engineering')
  expect(page.text()).toContain('RUN-20261213T100002Z-000002')
  expect(page.text()).toContain('◉ Owner · human key')
  expect(page.container.querySelectorAll('.card a[href*="drafts"]')).toHaveLength(0)
  page.unmount()
})
