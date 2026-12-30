import {afterEach,describe,expect,it,vi} from 'vitest'
import {View} from './App'
import {screens} from './navigation'
import {fixture,fixtureFor,render,serve} from './harness'

afterEach(() => vi.unstubAllGlobals())

// Every screen in every state, drawn from the fixtures of the contract: no exception, and the state is said (FR-164, FR-167, QR-024).
const routes = [...Object.keys(screens).filter(screen => screen !== 'new-project').map(screen => ({screen, query:'', ...(['engineering','traceability','graph','releases','network'].includes(screen) && {project:'trusscalc'})})),
  {screen:'project', project:'trusscalc', query:''}, {screen:'intent', project:'trusscalc', query:''}, {screen:'session', project:'trusscalc', query:''}]

describe.each(routes)('screen $screen', route => {
  it.each(['normal','empty','partial','error'])('FR-164 FR-167 QR-024 draws the state %s', async state => {
    serve(url => fixtureFor(url, {overview:state === 'empty' ? 'empty' : state === 'partial' ? 'partial' : state, inbox:state === 'partial' ? 'warning' : state,
      portfolio:state === 'error' ? 'error' : 'normal', session:state, plans:state, workflow:state, lifecycle:state === 'partial' ? 'warning' : state, project:state === 'normal' ? 'warning' : state, projects:state, drafts:state === 'partial' ? 'normal' : state,
      memory:state, network:state, settings:state, 'agent-registry':state, conversation:state === 'partial' ? 'failed' : state}))
    const page = await render(<View route={{...route, screen:route.screen}}/>)
    expect(page.text().length).toBeGreaterThan(0)
    if (state === 'error' && route.screen !== 'intent') expect(page.container.querySelector('[role=alert]')).not.toBeNull()
    page.unmount()
  })

  it('FR-164 says that it is loading while no answer came', async () => {
    serve(() => new Promise(() => {}))
    const page = await render(<View route={{...route, screen:route.screen}}/>)
    expect(page.container.querySelector('[role=status]')?.textContent).toMatch(/Loading/)
    page.unmount()
  })
})

it('FR-190 SR-056 the session card shows the projects and the budget per plan beside the other bounds', async () => {
  serve(url => fixtureFor(url, {session:'widened'}))
  const page = await render(<View route={{screen:'session', project:'trusscalc', query:''}}/>)
  expect(page.text()).toContain('Projectsexample/trusscalc')
  expect(page.text()).toContain('Budget per plan (USD)25')
  expect(page.text()).toContain('Hours at most12')
  page.unmount()
})

it('SR-056 a policy of before ADR-0022 states no projects and no budget per plan: null is "not stated"', async () => {
  serve(url => fixtureFor(url, {session:'normal'}))                 // projects and budget_per_plan_usd are null
  const page = await render(<View route={{screen:'session', project:'trusscalc', query:''}}/>)
  expect(page.text()).toContain('Projectsnot stated')
  expect(page.text()).toContain('Budget per plan (USD)not stated')
  page.unmount()
})

it('FR-164 a value the core does not deliver is "not available", never computed', async () => {
  const session = fixture('session.normal')
  delete session.data.projects
  delete session.data.budget_per_plan_usd
  serve(url => url.endsWith('/session') ? session : fixtureFor(url))
  const page = await render(<View route={{screen:'session', project:'trusscalc', query:''}}/>)
  expect(page.text()).toContain('Projectsnot available')
  expect(page.text()).toContain('Budget per plan (USD)not available')
  expect(page.text()).not.toMatch(/undefined|NaN|\[object/)
  page.unmount()
})
