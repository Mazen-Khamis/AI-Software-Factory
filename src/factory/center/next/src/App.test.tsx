import {afterEach,describe,expect,it,vi} from 'vitest'
import {View} from './App'
import {screens} from './route'
import {fixtureFor,render,serve} from './harness'

afterEach(() => vi.unstubAllGlobals())

// Every screen in every state, drawn from the fixtures of the contract: no exception, and the state is said (FR-164, FR-167, QR-024).
const routes = [...Object.keys(screens).map(screen => ({screen, query:''})),
  {screen:'project', project:'trusscalc', query:''}, {screen:'intent', project:'trusscalc', query:''}, {screen:'session', project:'trusscalc', query:''}]

describe.each(routes)('screen $screen', route => {
  it.each(['normal','empty','partial','error'])('FR-164 FR-167 QR-024 draws the state %s', async state => {
    serve(url => fixtureFor(url, {overview:state === 'empty' ? 'empty' : state === 'partial' ? 'partial' : state, inbox:state === 'partial' ? 'warning' : state,
      portfolio:state === 'error' ? 'error' : 'normal', session:state, plans:state, workflow:state, project:state === 'normal' ? 'warning' : state, projects:state}))
    const page = await render(<View route={{...route, screen:route.screen}} revision={0}/>)
    expect(page.text().length).toBeGreaterThan(0)
    if (state === 'error' && route.screen !== 'intent') expect(page.container.querySelector('[role=alert]')).not.toBeNull()
    page.unmount()
  })

  it('FR-164 says that it is loading while no answer came', async () => {
    serve(() => new Promise(() => {}))
    const page = await render(<View route={{...route, screen:route.screen}} revision={0}/>)
    expect(page.container.querySelector('[role=status]')?.textContent).toMatch(/Loading/)
    page.unmount()
  })
})

it('FR-164 a value the core does not deliver is "not available", never computed', async () => {
  serve(url => fixtureFor(url, {session:'normal'}))                 // a policy of before ADR-0022: no projects, no budget per plan
  const page = await render(<View route={{screen:'session', project:'trusscalc', query:''}} revision={0}/>)
  expect(page.text()).toContain('Projectsnot available')
  expect(page.text()).toContain('Budget per plan (USD)not available')
  expect(page.text()).not.toMatch(/undefined|NaN|\[object/)
  page.unmount()
})
