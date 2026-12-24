// The public read-only view (FR-166, FR-194): the same screens from FACTORY_DATA, with no control, no token and no request.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {fixture,flush,render} from './harness'
import drafts from './test-fixtures/drafts.normal.json'
import questions from './test-fixtures/draft.questions.json'
import ready from './test-fixtures/draft.ready.json'

const snapshot = Object.fromEntries([['overview','overview.normal'], ['portfolio','portfolio.normal'], ['inbox','inbox.normal'], ['projects','projects.normal'],
  ['projects/trusscalc','project.warning'], ['projects/trusscalc/session','session.widened'], ['projects/trusscalc/plans','plans.normal'],
  ['projects/trusscalc/workflow','workflow.normal'], ['plans/PLN-20261213T100000Z-1a2b3c/live','plan-live.paused']].map(([key,name]) => [key, fixture(name)]))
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
  expect(page.text()).not.toContain('Ask the assistant')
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
  expect(plans.text()).toContain('paused')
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
