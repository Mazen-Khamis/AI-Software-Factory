// Approve, reject and merge of a change side by side on every screen that offers one of them (issue #150, W9; FR-174).
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {View} from './App'
import {button,click,dialog,fixture,fixtureFor,flush,posts,render,serve} from './harness'

const RUN = 'RUN-20261202T140733Z-a81c27', MERGED = 'RUN-20261201T091502Z-3f9a0c'
const waiting = fixture('inbox.normal').data.items.find((item:{run:string}) => item.run === RUN)
const inboxOf = (...items:unknown[]) => ({...fixture('inbox.normal'), data:{items, count:items.length}})
const toMerge = {...waiting, kind:'merge', record:'APR-20261206T093000Z-7c1d2e', reason:'approved and not merged', command:'factory merge ' + RUN}
const screens = [['decisions'],['mission'],['project']]
const view = (screen:string) => render(<View route={{screen, project:'trusscalc', query:''}} revision={0}/>)

// The controls of the run on the page: on the screen of the project those of its row, elsewhere those of its item.
function controls(container:Element, run = RUN) {
  const place = [...container.querySelectorAll('tr,article')].find(node => node.textContent!.includes(run) && button(node,'Merge the change'))
  if (!place) throw Error('no place shows the change of ' + run)
  return Object.fromEntries(['Approve the change','Reject the change','Merge the change'].map(label => {
    const found = button(place,label) as HTMLButtonElement
    return [label, {node:found, disabled:found.disabled, why:document.getElementById(found.getAttribute('aria-describedby') ?? '')?.textContent}]
  }))
}

beforeEach(() => { document.head.innerHTML = '<meta name="factory-token" content="tok">' })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = '' })

it.each(screens)('#150 W9 FR-174 %s: a change that waits is approved or rejected here, and its merge says why it does not apply yet', async screen => {
  serve(url => url.includes('/inbox') ? inboxOf(waiting) : fixtureFor(url, {project:'warning', session:'widened'}))
  const page = await view(screen)
  const found = controls(page.container)
  expect([found['Approve the change'].disabled, found['Reject the change'].disabled]).toEqual([false,false])
  expect(found['Merge the change'].disabled).toBe(true)
  expect(found['Merge the change'].why).toBe('the change is not approved yet')
  page.unmount()
})

it.each(screens)('#150 W9 FR-174 %s: once approved, the same place merges it, in a dialog of its own that names what is merged', async screen => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.mergeChange') :
    url.includes('/inbox') ? inboxOf(toMerge) : fixtureFor(url, {project:'warning', session:'widened'}))
  const page = await view(screen)
  const found = controls(page.container)
  expect(found['Approve the change'].disabled && found['Reject the change'].disabled).toBe(true)
  expect(found['Approve the change'].why).toBe('the change is approved already')
  await click(found['Merge the change'].node)
  for (const named of ['TASK-0002', RUN, 'e8a9f90', 'passed', 'APR-20261206T093000Z-7c1d2e', 'SES-20261220T070000Z-7a8b9c', 'Policy clause', 'factory merge ' + RUN])
    expect(dialog()!.textContent).toContain(named)
  expect(posts(calls)).toHaveLength(0)
  await click(button(dialog()!,'Merge the change'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/changes/' + RUN + '/merge'])
  page.unmount()
})

it('#150 W9 FR-174 the approval is one operation: after it the inbox is read again and the merge is a click of its own', async () => {
  let approved = false
  const calls = serve((url,init) => {
    if (init?.method === 'POST') { approved = true; return fixture('decision.normal') }
    return url.includes('/inbox') ? inboxOf(approved ? toMerge : waiting) : fixtureFor(url, {project:'warning', session:'widened'})
  })
  const {App} = await import('./App')
  vi.stubGlobal('EventSource', class { close() {} })
  location.hash = '#/projects/trusscalc'
  const page = await render(<App/>)
  await click(controls(page.container)['Approve the change'].node)
  expect(dialog()!.textContent).toContain('EV-20261202T143958Z-b3a7c4')
  await click(button(dialog()!,'Approve the change'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/changes/' + RUN + '/approve'])
  await click(button(dialog()!,'Close'))
  await flush()
  expect(controls(page.container)['Merge the change'].disabled).toBe(false)
  expect(posts(calls)).toHaveLength(1)
  page.unmount()
  location.hash = ''
})

it('#150 W9 a run whose change waits for nothing, or whose inbox cannot be read, has both controls disabled with the reason', async () => {
  serve(url => fixtureFor(url, {project:'warning', session:'widened'}))
  const page = await view('project')
  const merged = controls(page.container,MERGED)
  expect(Object.values(merged).every(control => control.disabled && control.why?.startsWith('nothing of this change waits'))).toBe(true)
  page.unmount()
  serve(url => fixtureFor(url, {project:'warning', session:'widened', inbox:'error'}))
  const blind = await view('project')
  expect(Object.values(controls(blind.container)).every(control => control.disabled && control.why?.includes('not available'))).toBe(true)
  blind.unmount()
  const project = fixture('project.warning')
  project.data.runs[1].rejection = 'REJ-20261206T093000Z-7c1d2e'
  serve(url => url.includes('/inbox') ? inboxOf() : url.endsWith('/projects/trusscalc') ? project : fixtureFor(url, {project:'warning'}))
  const rejected = await view('project')
  expect(controls(rejected.container)['Merge the change'].why).toBe('the change was rejected: REJ-20261206T093000Z-7c1d2e')
  rejected.unmount()
})

it('#150 W9 FR-192 without a session the approval names the command for the terminal and the merge its reason', async () => {
  serve(url => url.includes('/inbox') ? inboxOf(waiting) : fixtureFor(url, {project:'warning', session:'empty'}))
  const page = await view('decisions')
  const approve = controls(page.container)['Approve the change'].node
  expect(approve.disabled).toBe(true)
  expect(approve.parentElement!.textContent).toContain('factory approve change ' + RUN)
  page.unmount()
})
