// The overview and the inbox of D3: the next step, the figures, the brief of a decision and the signatures, all from the records.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {App,View} from './App'
import {button,click,fixture,fixtureFor,render,serve} from './harness'
import {signaturesOf} from './Signatures'

const view = (screen:string, project?:string, view?:string) => render(<View route={{screen, project, view, query:''}}/>)
const card = (container:Element, title:string) => [...container.querySelectorAll('section')].find(node => node.querySelector('h2')?.textContent?.startsWith(title))!
const items = fixture('inbox.normal').data.items

beforeEach(() => { document.head.innerHTML = '<meta name="factory-token" content="tok">' })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = '' })

it('FR-141 the overview shows the first item of the core as the next step, with its controls, and one line for each other', async () => {
  serve(url => fixtureFor(url))
  const page = await view('mission'), next = card(page.container,'Next step')
  expect(next.querySelectorAll('.brief')).toHaveLength(1)
  expect(next.querySelector('article')!.textContent).toContain(items[0].project + ' · ' + items[0].task)
  expect(button(next,'Retry')).not.toBeNull()
  expect([...next.querySelectorAll('.queue li')].map(line => line.querySelector('a')!.textContent)).toEqual(items.slice(1).map((item:any) => item.project + ' · ' + item.task))
  page.unmount()
})

it('FR-141 an overview where nothing waits says so and names what would appear', async () => {
  serve(url => fixtureFor(url,{inbox:'empty'}))
  const page = await view('project','trusscalc')
  expect(card(page.container,'Next step').textContent).toContain('Nothing waits for you')
  page.unmount()
})

it('FR-160 the six figures of a project are those of the answer', async () => {
  serve(url => fixtureFor(url,{project:'live'}))
  const page = await view('project','trusscalc'), given = Object.values(fixture('project.live').data.summary as Record<string,number>).map(String)
  expect([...page.container.querySelectorAll('.totals dd')].map(node => node.textContent).sort()).toEqual(given.sort())
  page.unmount()
})

it('FR-164 a figure the core does not deliver is a dash, never a zero', async () => {
  const project = fixture('project.live')
  delete project.data.summary
  serve(url => /\/projects\/trusscalc$/.test(url) ? project : fixtureFor(url))
  const page = await view('project','trusscalc')
  expect([...page.container.querySelectorAll('.totals dd')].map(node => node.textContent)).toEqual(Array(6).fill('–'))
  page.unmount()
})

it('FR-164 the brief of a change has the six parts: evidence and cost of this very run, and planned where no record holds a part', async () => {
  serve(url => fixtureFor(url))
  const page = await view('decisions','trusscalc')
  expect(page.container.querySelector('.counter')!.textContent).toBe('2')       // those of the project, not of all
  const brief = [...page.container.querySelectorAll('article')].find(node => node.textContent!.includes('Change to approve'))!.querySelector('.brief')!
  const parts = Object.fromEntries([...brief.querySelectorAll('.facts > div')].map(row => [row.querySelector('dt')!.textContent![0], row.querySelector('dd')!.textContent!]))
  expect(Object.keys(parts)).toEqual(['1','2','3','4','5','6'])
  expect(parts[2]).toMatch(/Approve the change · Signs the change.*Reject the change · Signs the rejection.*Or leave it waiting/)
  expect(parts[3]).toMatch(/PLANNED.*G-12/)
  expect(parts[4]).toContain('EV-20261202T143958Z-b3a7c4')
  expect(parts[4]).toContain('REV-20261124T204452Z-5e6f72')
  expect(parts[4]).not.toContain('000002')
  expect(parts[5]).toMatch(/an estimate, not billed.*PLANNED/)
  expect(parts[6]).toContain('The work waits')
  page.unmount()
})

it('FR-164 a decision whose chain holds nothing about the run says so, and shows its record alone', async () => {
  serve(url => fixtureFor(url,{lifecycle:'empty'}))
  const page = await view('decisions','beamcheck')
  const text = page.container.querySelector('.brief')!.textContent!
  expect(text).toContain(items[0].record)
  expect(text).toMatch(/holds nothing more|not available/)
  expect(text).toContain('No cost is recorded for the run.')
  page.unmount()
})

it('FR-161 every signature stands once, latest first, with everything it covers and the mark of its signer', async () => {
  const chains = fixture('lifecycle.normal').data, all = signaturesOf(chains)
  expect(new Set(all.map(one => one.id)).size).toBe(all.length)
  expect(all.map(one => one.at)).toEqual(all.map(one => one.at).sort().reverse())
  expect(all.find(one => one.id === 'APR-20261213T101000Z-2b3c4d')!.covers).toEqual(expect.arrayContaining(['REQ-0001','PLN-20261213T100000Z-1a2b3c','tests of TASK-0001']))
  serve(url => fixtureFor(url))
  const page = await view('mission'), text = card(page.container,'Recent signatures').textContent!
  for (const mark of ['You · human key','Session','Plan · grade 1']) expect(text).toContain(mark)
  page.unmount()
})

it('FR-161 a project without a signature says what would appear', async () => {
  serve(url => fixtureFor(url,{lifecycle:'empty'}))
  const page = await view('decisions','trusscalc','history')
  expect(card(page.container,'Decision history').textContent).toContain('Nothing is signed yet')
  page.unmount()
})

it('the planned parts of a brief leave with "Show planned"', async () => {
  vi.stubGlobal('EventSource', class { close() {} })
  vi.stubGlobal('scrollTo', async () => {})
  location.hash = '#/projects/trusscalc/decisions'
  serve(url => fixtureFor(url))
  const page = await render(<App/>)
  const brief = () => page.container.querySelector('.brief')!.textContent!
  expect(brief()).toContain('3 · Recommendation')
  await click(page.container.querySelector('[role=switch]'))
  expect(brief()).not.toMatch(/PLANNED|Recommendation/)
  expect(brief()).toContain('6 · If nobody decides')
  page.unmount()
  location.hash = ''
})

it('FR-161 the inbox is grouped by what an item needs, as the action catalog of the core says it, and every item stands once', async () => {
  serve(url => fixtureFor(url))
  const page = await view('decisions'), groups = [...page.container.querySelectorAll('.group-of')]
  expect(groups.map(group => group.querySelector('h3')!.textContent)).toEqual(['Approval required · ' + items.length])
  expect(groups[0].querySelectorAll('article')).toHaveLength(items.length)
  page.unmount()
  serve(url => fixtureFor(url,{inbox:'plans'}))
  const plans = await view('decisions')
  expect([...plans.container.querySelectorAll('.group-of > h3')].map(node => node.textContent)).toEqual(['Approval required · 1','Pre-authorised · 1'])
  plans.unmount()
})

it('FR-161 FR-190 a draft whose next step is the owner\'s stands in the inbox and leads to its page; the history holds every signature', async () => {
  serve(url => fixtureFor(url))
  serve(url => fixtureFor(url,{inbox:'drafts'}))
  const page = await view('decisions','trusscalc'), waiting = fixture('inbox.drafts').data.items as {task:string, plan:string|null, command:string}[]
  const items = [...page.container.querySelectorAll('.group-of article')]
  expect(items.map(item => item.querySelector('.row a')!.getAttribute('href')).sort()).toEqual(waiting.map(item => '#/projects/trusscalc/drafts/tasks/' + item.task).sort())
  for (const {command} of waiting) expect(page.text()).toContain(command)
  expect(page.text()).toContain('Approve the plan · ')           // the draft with a plan is approved as a plan
  expect(page.text()).not.toContain('In the network')            // the network holds no draft
  expect(page.text()).not.toContain('Nothing waits')
  page.unmount()
  const history = await view('decisions','trusscalc','history')
  expect(card(history.container,'Decision history').querySelectorAll('.signatures > li')).toHaveLength(signaturesOf(fixture('lifecycle.normal').data).length)
  expect(history.text()).toContain('Approved by the plans of trusscalc')
  history.unmount()
})
