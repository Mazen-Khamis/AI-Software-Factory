// The screen "Engineering": the nine links of each task from the resource `lifecycle` (function map 3.3; FR-120, FR-161, FR-164).
import {afterEach,expect,it,vi} from 'vitest'
import {View} from './App'
import {ShowPlanned} from './Availability'
import {fixture,fixtureFor,flush,render,serve} from './harness'
import type {Lifecycle} from '../generated/lifecycle'

afterEach(() => vi.unstubAllGlobals())

async function open(state:string, {task,project = 'trusscalc',planned = true}:{task?:string, project?:string, planned?:boolean} = {}) {
  const calls = serve(url => fixtureFor(url,{lifecycle:state}))
  const page = await render(<ShowPlanned value={planned}><View route={{screen:'engineering', project:project || undefined, task, query:''}}/></ShowPlanned>)
  const chain = (id:string) => [...page.container.querySelectorAll('main details, section > details')].find(node => node.querySelector('summary')!.textContent!.startsWith(id))!
  const row = (id:string, link:string) => [...chain(id).querySelectorAll('tbody > tr')].find(node => node.querySelector('th')!.textContent === link)
  return {...page, calls, chain, row}
}

it('FR-120 FR-161 every task has its nine links in the order of the core, with each reason and record of the answer', async () => {
  const page = await open('normal'), data = fixture('lifecycle.normal').data as Lifecycle
  for (const task of data.tasks) {
    expect([...page.chain(task.id).querySelectorAll('tbody th')].map(node => node.textContent)).toEqual(data.links)
    for (const link of task.links) {
      const text = page.row(task.id,link.id)!.textContent!
      if (link.reason) expect(text).toContain(link.reason)
      for (const entry of [...link.current, ...link.history]) expect(text).toContain(/^[0-9a-f]{40}$/.test(entry.id) ? entry.id.slice(0,7) : entry.id)
    }
  }
  expect(page.calls.every(call => !call.init?.method)).toBe(true)
  expect(page.container.querySelectorAll('button')).toHaveLength(0)
  page.unmount()
})

it('QR-024 FR-164 each of the six states of a link has a word, a shape and a colour of its own class', async () => {
  const page = await open('warning'), data = fixture('lifecycle.warning').data as Lifecycle
  const words:Record<string,string> = {recorded:'● Recorded', not_yet:'○ Not yet', absent:'– Absent', stale:'■ Stale',
    invalid:'✕ Invalid', planned:'◌ PLANNED'}
  const links = data.tasks.flatMap(task => task.links.map(link => ({task:task.id, ...link})))
  expect(new Set(links.map(link => link.state))).toEqual(new Set(Object.keys(words)))
  for (const {task,id,state} of links) {
    const cell = page.row(task,id)!.querySelectorAll('td')[0]
    expect(cell.textContent, task + ' ' + id).toContain(words[state])
    expect(cell.querySelector(state === 'planned' ? '.availability.planned' : 'strong.' + state), task + ' ' + id).not.toBeNull()
  }
  expect(page.text()).toContain('▲ PLN-20261213T100000Z-9f9f9f cannot be read')             // partial: the others are shown
  expect(page.chain('TASK-0002').querySelector('summary')!.textContent).toContain('requirement ■ Stale')
  expect(page.row('TASK-0002','requirement')!.textContent).toContain('■ StaleDoes not count: ')
  page.unmount()
})

it('FR-164 a part of a link without a source is marked as a part, and without "Show planned" nothing planned is left', async () => {
  const page = await open('warning')
  expect(page.row('TASK-0001','merge')!.textContent).toContain('◌ PLANNED · only a part of this link')
  expect(page.row('TASK-0001','merge')!.textContent).toContain('● Recorded')
  page.unmount()
  const without = await open('warning',{planned:false})
  expect(without.container.innerHTML).not.toMatch(/planned/i)
  expect(without.row('TASK-0005','review')).toBeUndefined()
  without.unmount()
})

it('FR-161 IR-032 the mark of the signer stands where the resource names one, and nowhere else', async () => {
  const page = await open('normal')
  const marks = (task:string, link:string) => [...page.row(task,link)!.querySelectorAll('.signer-mark')].map(node => node.textContent)
  expect([marks('TASK-0001','approval'),marks('TASK-0002','approval'),marks('TASK-0001','plan')]).toEqual([['▣ Plan · grade 1'],['◐ Session'],['◉ You · human key']])
  for (const link of ['intent','code','results','review','merge']) expect(marks('TASK-0001',link), link).toEqual([])
  page.unmount()
})

it('FR-120 earlier records are folded, a cost that was not reported is "not available", and a record leads to its screen', async () => {
  const answer = fixture('lifecycle.normal')
  answer.data.tasks[0].links[3].current[0].estimated_cost_usd = null
  serve(url => url.endsWith('/lifecycle') ? answer : fixtureFor(url))
  const page = await render(<View route={{screen:'engineering', project:'trusscalc', query:''}}/>)
  const code = page.container.querySelectorAll('section > details')[0].querySelectorAll('tbody > tr')[3]
  expect(code.querySelector('details')!.open).toBe(false)
  expect(code.querySelector('details summary')!.textContent).toBe('Earlier · 1')
  expect(code.textContent).toContain('estimated USD not available')
  const run = answer.data.tasks[0].links[3].current[0].id
  expect(code.querySelector('a')!.getAttribute('href')).toBe('#/projects/trusscalc/tasks/TASK-0001/runs/' + run)
  const targets = [...page.container.querySelectorAll('section > details:first-of-type a')].map(node => node.getAttribute('href'))
  expect(targets).toContain('#/projects/trusscalc/plans')
  expect(targets).toContain('#/projects/trusscalc/drafts/tasks/TASK-0003')
  page.unmount()
})

it('FR-167 the address opens the chain of its task; without one the first is open', async () => {
  for (const task of [undefined,'TASK-0002']) {
    const page = await open('normal',{task})
    expect([...page.container.querySelectorAll<HTMLDetailsElement>('section > details')].filter(node => node.open).map(node => node.querySelector('summary')!.textContent!.slice(0,9)))
      .toEqual([task ?? 'TASK-0001'])
    page.unmount()
  }
})

it('FR-164 without a project the screen says that one must be chosen and asks for no chain; without a task it says what would appear', async () => {
  const page = await open('normal',{project:''})
  expect(page.text()).toContain('No project is chosen')
  expect(page.calls.some(call => call.url.includes('lifecycle'))).toBe(false)
  page.unmount()
  const empty = await open('empty')
  expect(empty.text()).toContain('No task yet.')
  empty.unmount()
})

it('FR-161 an opened task shows what its links hold: intent, statement, goal and the names of its tests; the diff is planned', async () => {
  serve(url => fixtureFor(url,{project:'live'}))
  const page = await render(<View route={{screen:'engineering', project:'trusscalc', query:''}}/>)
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
  const page = await render(<View route={{screen:'engineering', project:'trusscalc', query:''}}/>)
  await flush()
  expect(page.container.querySelector('a[href^="https://github.com"]')!.getAttribute('href'))
    .toBe('https://github.com/example-org/trusscalc/compare/' + run.base_commit + '...' + '9'.repeat(40))
  page.unmount()
})
