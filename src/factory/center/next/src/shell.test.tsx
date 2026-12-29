// The foundation of the V4 command center: the four states of availability, the marks of a signer, the shell and what the
// signing dialog says. Each word with a shape, never a colour alone (QR-024, FR-164, FR-167, FR-174).
import {act} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {App,View} from './App'
import {Availability,ShowPlanned,type State} from './Availability'
import {SCOPE,TOOLS,WORKSPACE,screens,unbuilt} from './navigation'
import {parse} from './route'
import {SignerMark,signerOf} from './Signer'
import {Status} from './shared'
import {button,click,dialog,fixture,fixtureFor,render,serve,type Cases} from './harness'

let connect:(() => void)|undefined
beforeEach(() => { vi.stubGlobal('EventSource', class { set onopen(heard:() => void) { connect = heard } close() {} }) })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = ''; location.hash = ''; delete document.documentElement.dataset.theme })

async function open(hash:string, cases:Cases = {}) {
  serve(url => fixtureFor(url,cases))
  location.hash = hash
  return render(<App/>)
}
const planned = (container:Element) => button(container,'◉ Show planned') ?? button(container,'○ Show planned')

it.each<[State,string]>([['available','● Available · it works'], ['planned','◌ PLANNED · it works'], ['decision','◆ Pending decision · it works'],
  ['restricted','◈ Restricted · needs it works']])('QR-024 FR-164 the state %s is said with a word and a shape, and its disabled action names it as the reason', async (state,said) => {
  const page = await render(<Availability state={state} text="it works" action="Do it"/>)
  const control = button(page.container,'Do it')!
  expect(control.disabled).toBe(true)
  expect(document.getElementById(control.getAttribute('aria-describedby')!)!.textContent).toBe(said)
  expect(page.container.firstElementChild!.className).toBe('availability ' + state)
  page.unmount()
})

it('FR-164 with "Show planned" off, what is planned or waits for a decision is gone and the other two states stay', async () => {
  const states:State[] = ['available','planned','decision','restricted']
  const page = await render(<ShowPlanned value={false}>{states.map(state => <Availability key={state} state={state} text="x"/>)}</ShowPlanned>)
  expect(page.text()).toBe('● Available · x◈ Restricted · needs x')
  page.unmount()
})

it('FR-173 IR-032 an approval has exactly three marks, from the signer and the grade the contract names; none is guessed', async () => {
  expect(signerOf({approved_by:'human', grade:null})).toBe('human')
  expect(signerOf({approved_by:'session', grade:null})).toBe('session')
  expect(signerOf({approved_by:'session', grade:1})).toBe('plan')
  expect(signerOf({approved_by:null, grade:null})).toBeUndefined()
  const page = await render(<>{(['human','session','plan',undefined] as const).map(of => <p key={String(of)}><SignerMark of={of}/></p>)}</>)
  expect([...page.container.querySelectorAll('p')].map(node => node.textContent)).toEqual(['◉ You · human key','◐ Session','▣ Plan · grade 1','not available'])
  page.unmount()
})

it('IR-032 the attempts of a plan show who signed the approval of each change, a session approval without a grade included', async () => {
  const plans = fixture('plans.normal')
  const runs = plans.data.plans.flatMap((plan:{tasks:{runs:{approval:string|null, approved_by:string, grade:number|null}[]}[]}) => plan.tasks.flatMap(task => task.runs))
  Object.assign(runs[0], {approval:'APR-20261213T114000Z-6f7a8b', approved_by:'session', grade:null})
  Object.assign(runs[1], {approval:'APR-20261213T114000Z-6f7a8c', approved_by:'human', grade:null})
  serve(url => url.endsWith('/plans') ? plans : fixtureFor(url))
  const page = await render(<View route={{screen:'plans', project:'trusscalc', query:''}} revision={0}/>)
  const marks = [...page.container.querySelectorAll('td .signer-mark')].map(node => node.textContent)
  expect(marks.slice(0,2)).toEqual(['◐ Session','◉ You · human key'])
  page.unmount()
})

it.each([['verified','● verified'], ['implemented','▲ implemented'], ['stale','■ stale'], ['not approved','◇ not approved']])
('QR-024 the bare word %s of a record gets a shape', async (word,said) => {
  const page = await render(<Status of={word}/>)
  expect(page.text()).toBe(said)
  expect([...page.container.querySelector('strong')!.classList]).toEqual([word.replace(' ','-')])      // "not approved" is not drawn as approved
  page.unmount()
})

it('FR-167 the navigation leads to every screen of the chosen project, says where one is and what waits', async () => {
  const page = await open('#/projects/trusscalc/plans')
  const nav = page.container.querySelector('nav')!
  for (const key of ['decisions','drafts','plans','engineering','workflows','evidence','activity','agents','costs'])
    expect(nav.querySelector(`a[href="#/projects/trusscalc/${key}"]`)!.textContent, key).toContain(screens[key])
  for (const href of ['#/','#/projects','#/projects/trusscalc','#/projects/trusscalc/session']) expect(nav.querySelector(`a[href="${href}"]`), href).not.toBeNull()
  expect([...nav.querySelectorAll('[aria-current=page]')].map(node => node.textContent)).toEqual(['Plans'])
  const waiting = fixture('portfolio.normal').data.projects.find((row:{project:{id:string}}) => row.project.id === 'trusscalc').waiting.length
  expect(nav.querySelector('.counter')!.textContent).toBe(String(waiting))
  page.unmount()
})

it('FR-164 the navigation names every screen without a source, planned or with the RC that decides it, and the switch takes them away', async () => {
  const page = await open('#/projects/trusscalc')
  const listed = [...page.container.querySelectorAll('nav .unbuilt')]
  const keys = [...WORKSPACE.unbuilt, ...SCOPE.unbuilt, ...TOOLS.unbuilt]
  expect(new Set(keys)).toEqual(new Set(Object.keys(unbuilt)))
  expect(listed.map(node => node.textContent)).toEqual(keys.map(key => unbuilt[key].name + (unbuilt[key].decision ? unbuilt[key].decision + ' pending decision' : 'PLANNED')))
  const toggle = planned(page.container)!
  expect([toggle.getAttribute('role'),toggle.getAttribute('aria-checked')]).toEqual(['switch','true'])
  await click(toggle)
  expect(toggle.getAttribute('aria-checked')).toBe('false')
  expect(page.container.querySelectorAll('nav .unbuilt')).toHaveLength(0)
  expect(page.text()).not.toMatch(/PLANNED|pending decision/)
  page.unmount()
})

it.each(Object.keys(unbuilt))('FR-164 the screen %s shows its row of the function map and a disabled action with the reason, and no figure', async key => {
  const calls = serve(url => fixtureFor(url))
  const route = parse('#/projects/trusscalc/' + key), {name,decision,source} = unbuilt[key]
  expect(route.screen).toBe(key)
  const page = await render(<View route={route} revision={0}/>)
  for (const said of [name, source[2], 'section ' + source[0] + ', ' + source[1], decision ? '◆ Pending decision · ' + decision : '◌ PLANNED']) expect(page.text()).toContain(said)
  expect([...page.container.querySelectorAll('button')].every(control => control.disabled && control.getAttribute('aria-describedby'))).toBe(true)
  expect(page.container.querySelectorAll('table,.totals')).toHaveLength(0)
  expect(calls.every(call => !call.init?.method)).toBe(true)
  page.unmount()
})

it('FR-192 IR-026 the status bar says the connection and the open session until when, and Restricted where none is open', async () => {
  const page = await open('#/projects/trusscalc')
  const bar = page.container.querySelector('.status')!
  expect(bar.textContent).toContain('◇ Connecting…')
  await act(async () => connect!())
  expect(bar.textContent).toContain('● Connected')
  expect(bar.textContent).toContain('trusscalc · session until 2026-12-10 02:19:00 UTC · 10 approvals left')
  page.unmount()
  const closed = await open('#/projects/beamcheck')
  expect(closed.container.querySelector('.status')!.textContent).toContain('◈ Restricted · needs an open session')
  closed.unmount()
})

it('QR-024 dark is the default, light is offered; the assistant opens beside the screen and keeps its question', async () => {
  const page = await open('#/')
  expect(document.documentElement.dataset.theme).toBeUndefined()              // index.html says dark
  await click(button(page.container,'Light theme'))
  expect(document.documentElement.dataset.theme).toBe('light')
  await click(button(page.container,'Dark theme'))
  expect(document.documentElement.dataset.theme).toBe('dark')
  const dock = page.container.querySelector('aside.dock')!, toggle = button(page.container,'Ask the assistant')!
  expect([dock.hasAttribute('hidden'),toggle.getAttribute('aria-expanded'),toggle.getAttribute('aria-controls')]).toEqual([true,'false',dock.id])
  await click(toggle)
  expect([dock.hasAttribute('hidden'),toggle.getAttribute('aria-expanded')]).toEqual([false,'true'])
  page.unmount()
})

it('QR-024 the page is one header, one navigation, one main and one status bar, every control has a name, and the first link skips to the content', async () => {
  const page = await open('#/')
  for (const part of ['header.head','nav[aria-label]','main','footer.status','h1']) expect(page.container.querySelectorAll(part), part).toHaveLength(1)
  for (const control of page.container.querySelectorAll('button,a')) expect(control.textContent!.trim()).not.toBe('')
  for (const icon of page.container.querySelectorAll('svg')) expect(icon.getAttribute('aria-hidden')).toBe('true')
  await click(page.container.querySelector('a'))
  expect(document.activeElement).toBe(page.container.querySelector('main'))
  expect(location.hash).toBe('#/')
  page.unmount()
})

it('FR-164 the overview shows the totals of the portfolio as the core counts them', async () => {
  const page = await open('#/')
  const {totals} = fixture('portfolio.normal').data
  expect([...page.container.querySelectorAll('.totals dd')].map(node => node.textContent)).toEqual(
    [totals.projects,totals.waiting,totals.blockers,totals.by_status.blocked,totals.by_status.attention].map(String))
  page.unmount()
})

it.each([['decisions','Approve the change','What is signed','◐ Session','the policy lists change'], ['plans','Pause the plan','What runs','counts toward the session','the policy lists plan-control'],
  ['project','Start a run','What runs','No approval is signed','No clause of the policy']])('FR-174 ADR-0022 the dialog on %s, "%s", says what is signed, who signs and the clause', async (screen,label,...said) => {
  serve(url => fixtureFor(url, {session:'widened', project:'warning'}))
  const page = await render(<View route={{screen, project:'trusscalc', query:''}} revision={0}/>)
  await click(button(page.container,label))
  for (const part of said) expect(dialog()!.textContent).toContain(part)
  expect(dialog()!.querySelectorAll('dl')).toHaveLength(1)
  page.unmount()
})

it('QR-024 FR-164 the light of a project has the colour of its word, and the switcher names the chosen project also without a portfolio', async () => {
  const page = await open('#/projects/trusscalc', {project:'warning', portfolio:'error'})
  const light = [...page.container.querySelectorAll('strong')].find(node => node.textContent === '▲ Attention')!
  expect(light.className).toBe('attention')
  expect(page.container.querySelector<HTMLSelectElement>('.switcher select')!.value).toBe('trusscalc')
  expect(page.container.querySelector('.status')!.textContent).toContain('Session not available')
  page.unmount()
})
