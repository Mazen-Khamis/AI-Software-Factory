// The screens of D4: what a link holds, from requirement to test, and the engineering graph with its table (FR-120, FR-161).
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import type {Lifecycle} from '../generated/lifecycle'
import {View} from './App'
import {graphOf,impactOf,shownIn} from './graph'
import {button,click,fixture,fixtureFor,flush,render,serve} from './harness'

const draw = vi.hoisted(() => vi.fn((..._:unknown[]) => () => () => {}))
vi.mock('./graph-drawing',() => ({paint:draw}))
const data = fixture('lifecycle.normal').data as Lifecycle, graph = graphOf(data)
const view = (screen:string, more = {}) => render(<View route={{screen, project:'trusscalc', query:'', ...more}}/>)
const RUN = 'code:RUN-20261213T100002Z-000002', RESULT = 'results:EV-20261213T101000Z-000002'

beforeEach(() => { draw.mockClear() })
afterEach(() => vi.unstubAllGlobals())

it('FR-120 the graph holds every record of the chains once, and only arrows between records it holds', () => {
  const records = new Set(data.tasks.flatMap(task => task.links.flatMap(link => [...link.current,...link.history].map(entry => link.id + ':' + entry.id))))
  expect(new Set(graph.nodes.map(node => node.id))).toEqual(records)
  expect(graph.nodes).toHaveLength(records.size)
  for (const {from,to} of graph.arrows) expect(records.has(from) && records.has(to)).toBe(true)
  expect(new Set(graph.nodes.map(node => node.x + '/' + node.y)).size).toBe(records.size)
})

it('FR-120 a result, a review and an approval hang on the run they name, never on another run of the task', () => {
  const to = (from:string) => graph.arrows.filter(arrow => arrow.from === from).map(arrow => arrow.to)
  expect(to(RUN)).toEqual([RESULT,'review:REV-20261124T204452Z-5e6f7a'])
  expect(to('code:RUN-20261213T100001Z-000001')).toEqual(['results:EV-20261213T101000Z-000001'])
  expect(to('results:EV-20261213T101000Z-000001')).toEqual([])                        // it failed: no approval covers it
  expect(to(RESULT)).toEqual(['approval:APR-20261213T140000Z-6f7a8b'])
})

it('the impact of a record is everything after it; its focus is what it touches', () => {
  const impact = impactOf(graph,RUN)
  expect([...impact].map(id => id.split(':')[0])).toEqual(['code','results','review','approval','merge'])
  expect(shownIn(graph,'impact',RUN).nodes).toHaveLength(5)
  expect(shownIn(graph,'focus',RUN).nodes.map(node => node.kind).sort()).toEqual(['code','plan','results','review'])
  expect(shownIn(graph,'overview',RUN)).toBe(graph)
})

it('the table below the drawing holds the same records in each view, and a record is chosen from it', async () => {
  serve(url => fixtureFor(url))
  const page = await view('graph')
  await flush()
  const rows = () => [...page.container.querySelectorAll('tbody tr')], drawn = () => (draw.mock.lastCall![0] as {nodes:unknown[]}).nodes.length
  expect([rows().length,drawn()]).toEqual([graph.nodes.length,graph.nodes.length])
  await click([...page.container.querySelectorAll('td button')].find(node => node.textContent === 'RUN-20261213T100002Z-000002')!)
  await click(button(page.container,'Impact'))
  await flush()
  expect([rows().length,drawn(),draw.mock.lastCall![1]]).toEqual([5,5,RUN])
  expect(page.container.querySelector('tr[aria-selected]')!.textContent).toContain('RUN-20261213T100002Z-000002')
  page.unmount()
})

it('a drawing that cannot be made leaves the table and says so', async () => {
  draw.mockImplementationOnce(() => { throw Error('no canvas') })
  serve(url => fixtureFor(url))
  const page = await view('graph')
  await flush()
  expect(page.container.querySelector('[role=alert]')!.textContent).toContain('could not be drawn')
  expect(page.container.querySelectorAll('tbody tr')).toHaveLength(graph.nodes.length)
  page.unmount()
})

it('FR-161 an opened task shows what its links hold: intent, statement, goal and the names of its tests; the diff is planned', async () => {
  serve(url => fixtureFor(url,{project:'live'}))
  const page = await view('engineering')
  await flush()
  const held = Object.fromEntries([...page.container.querySelectorAll('.chain')[0].querySelectorAll('tbody > tr')].map(row =>
    [row.querySelector('th')!.textContent!, row.querySelector('.content')?.textContent ?? '']))
  expect(held.intent).toContain(fixture('draft.normal').data.intent.slice(0,40))
  expect(held.requirement).toContain('The tool must compute the member forces')
  expect(held.plan).toContain('Report the force of every member')
  expect(held.tests).toContain('tests/acceptance/test_member_forces.py')
  expect(held.code).toContain('PLANNED · the diff of the change')
  expect(page.container.querySelectorAll('.chain')[1].querySelector('.content')).toBeNull()      // not read before it is opened
  page.unmount()
})

it('FR-120 the change names its two commits and where to compare them, once the chain knows the run', async () => {
  const chain = fixture('chain.normal'), run = chain.data.tasks[0].runs[0]
  run.run = 'RUN-20261213T100002Z-000002'
  serve(url => url.includes('/chains/') ? chain : fixtureFor(url))
  const page = await view('engineering')
  await flush()
  expect(page.container.querySelector('a[href^="https://github.com"]')!.getAttribute('href'))
    .toBe('https://github.com/example-org/trusscalc/compare/' + run.base_commit + '...' + '9'.repeat(40))
  page.unmount()
})

it('FR-120 a requirement without a task is a gap that is named; a task shows its test files, their approval and the result', async () => {
  const project = fixture('project.live')
  project.data.requirements.push({id:'REQ-0009', state:null, statement:'A statement nobody works on.', tasks:[]})
  serve(url => /\/projects\/trusscalc$/.test(url) ? project : fixtureFor(url))
  const page = await view('traceability')
  await flush()
  const of = (id:string) => [...page.container.querySelectorAll('article')].find(node => node.textContent!.startsWith(id))!
  expect(of('REQ-0009').textContent).toContain('▲ No task')
  const row = of('REQ-0001').querySelector('tbody tr')!.textContent!
  for (const text of ['TASK-0001','tests/acceptance/test_member_forces.py','● Recorded','EV-20261213T101000Z-000002','● passed']) expect(row).toContain(text)
  page.unmount()
})
