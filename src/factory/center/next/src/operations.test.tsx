// The screens of D5: what is at work, the plans with their budgets, the stops, the runs over time and the board (FR-191, FR-164).
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {View} from './App'
import {fixture,fixtureFor,flush,render,serve} from './harness'

const paint = vi.hoisted(() => vi.fn((..._:unknown[]) => () => () => {}))
vi.mock('./bar-chart',() => ({paint}))
const view = async (screen:string, more = {}) => {
  const page = await render(<View route={{screen, project:'trusscalc', query:'', ...more}}/>)
  await flush()
  return page
}
const card = (container:Element, title:string) => [...container.querySelectorAll('section')].find(node => node.querySelector('h2')?.textContent?.startsWith(title))!

beforeEach(() => { paint.mockClear() })
afterEach(() => vi.unstubAllGlobals())

it('#149 every open run stands under "At work now" with the job of its agent, and no ended one', async () => {
  serve(url => fixtureFor(url,{project:'live'}))
  const page = await view('operations'), runs = fixture('project.live').data.runs as {run:string, outcome:string}[]
  const rows = [...card(page.container,'At work now').querySelectorAll('tbody tr')].map(row => row.textContent!)
  const open = runs.filter(run => run.outcome === 'open')
  expect(open.length).toBeGreaterThan(1)
  expect(rows).toHaveLength(open.length)
  open.forEach((run,index) => expect(rows[index]).toContain(run.run))
  expect(rows[0]).toContain('◇ Queued')
  page.unmount()
})

it('FR-191 a plan shows its budget as a bar with its numbers, and "not available" where no cost is known', async () => {
  const plans = fixture('plans.normal')
  plans.data.plans.push({...plans.data.plans[0], plan:'PLN-20261214T100000Z-000002', used:{...plans.data.plans[0].used, cost_usd:null}})
  serve(url => url.endsWith('/plans') ? plans : fixtureFor(url))
  const page = await view('operations'), budgets = [...card(page.container,'Plans and budgets').querySelectorAll('.budget')]
  expect(budgets[0].textContent).toContain('31 of 80')
  expect(budgets[0].textContent).toContain('0.17 of 0.42')
  expect([...budgets[0].querySelectorAll('meter')].map(bar => [bar.getAttribute('value'),bar.getAttribute('max')])).toEqual([['31','80'],['0.17','0.42']])
  expect(budgets[1].textContent).toContain('Estimated costnot available')
  page.unmount()
})

it('#151 the last stops stand with their reason, latest first', async () => {
  const plans = fixture('plans.normal'), stop = fixture('workflow.normal').data.requirements.flatMap((one:any) => one.tasks).find((task:any) => task.last_stop).last_stop
  plans.data.plans[0].last_stop = {...stop, at:'2026-12-28T10:00:00Z', text:'the budget of the plan is used'}
  serve(url => url.endsWith('/plans') ? plans : fixtureFor(url))
  const page = await view('operations'), found = [...card(page.container,'Recent stops').querySelectorAll('article')].map(node => node.textContent!)
  expect(found).toHaveLength(2)
  expect(found[0]).toContain('the budget of the plan is used')
  expect(found[1]).toContain('no approval covers its current states')
  page.unmount()
})

it('ADR-0028 the chart holds the ended runs in the order they started, the table the same; without one nothing is drawn', async () => {
  serve(url => fixtureFor(url,{workflow:'warning'}))
  const page = await view('operations'), bars = paint.mock.lastCall![0] as {name:string, value:number}[]
  expect(bars.map(bar => bar.name)).toEqual([...bars.map(bar => bar.name)].sort())
  expect(bars.map(bar => bar.value)).toEqual([23.6,23.6,22.7,21.5])
  expect(card(page.container,'How long').querySelectorAll('tbody tr')).toHaveLength(bars.length)
  page.unmount()
  paint.mockClear()
  serve(url => fixtureFor(url,{workflow:'empty'}))
  const empty = await view('operations')
  expect(empty.text()).toContain('No run has ended yet')
  expect(paint).not.toHaveBeenCalled()
  empty.unmount()
})

it('FR-164 the board has a column per state of the core, every task in one of them, and nothing to move', async () => {
  serve(url => fixtureFor(url,{lifecycle:'warning'}))
  const page = await view('releases'), tasks = fixture('lifecycle.warning').data.tasks as {id:string, status:string|null}[]
  const columns = [...page.container.querySelectorAll('.board section')]
  expect(columns.map(node => node.getAttribute('aria-label'))).toEqual(['○ Draft','▲ Not approved','● Approved','▲ Implemented','● Verified','■ Stale'])
  const order = [null,'not approved','approved','implemented','verified','stale']
  for (const task of tasks) expect(columns.filter(node => [...node.querySelectorAll('article > a')].some(one => one.textContent === task.id)).map(node => columns.indexOf(node)))
    .toEqual([order.indexOf(task.status)])
  expect(page.container.querySelectorAll('button, [draggable]')).toHaveLength(0)
  expect(page.text()).toContain('a backlog in the owner’s order · FR missing')
  page.unmount()
})

it('FR-167 the address of a plan shows that plan alone, with the way back to all', async () => {
  const plans = fixture('plans.normal'), second = 'PLN-20261214T100000Z-000002'
  plans.data.plans.push({...plans.data.plans[0], plan:second})
  serve(url => url.endsWith('/plans') ? plans : fixtureFor(url))
  const page = await view('plans',{plan:second})
  expect([...page.container.querySelectorAll('article > h3')].map(node => node.textContent)).toEqual([second])
  expect(page.text()).toContain('← All plans of trusscalc')
  page.unmount()
})

it('FR-161 FR-191 the live operations of the workspace show each project as the core counts it, and what no record measures as planned', async () => {
  serve(url => fixtureFor(url))
  const page = await view('operations',{project:undefined}), rows = fixture('portfolio.normal').data.projects
  const lines = [...card(page.container,'At a glance').querySelectorAll('tbody tr')].map(row => [...row.children].map(cell => cell.textContent))
  expect(lines.map(line => [line[0],line[2],line[3],line[4]])).toEqual(rows.map((row:any) => [row.project.id, ...[row.runs.open,row.runs.merged,row.waiting.length].map(String)]))
  expect(lines[0][6]).toContain('◐ until 2026-12-10 02:19:00 UTC')
  expect([...page.container.querySelectorAll('nav[aria-label="Projects shown"] a')].map(node => node.getAttribute('href'))).toEqual(['#/operations', ...rows.map((row:any) => '#/projects/' + row.project.id + '/operations')])
  expect(page.container.querySelector('.planned-list')!.textContent).toContain('◌ PLANNED · no record measures these yet')
  page.unmount()
})
