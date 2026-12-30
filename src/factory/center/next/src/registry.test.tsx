// The agent registry (FR-203, ADR-0026) and the settings of the workspace (FR-204), each part with its state (FR-161).
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import type {AgentRegistry} from '../generated/agent-registry'
import type {Settings} from '../generated/settings'
import {App} from './App'
import {button,click,failure,fixture,fixtureFor,posts,render,serve,type Cases} from './harness'
import {link,parse} from './route'

beforeEach(() => vi.stubGlobal('EventSource', class { close() {} }))
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = ''; location.hash = '' })

async function open(hash:string, cases:Cases = {}, answer = (url:string) => fixtureFor(url,cases)) {
  const calls = serve(answer)
  location.hash = hash
  const page = await render(<App/>)
  return {...page, calls, main:page.container.querySelector('main')!}
}
const card = (container:Element, title:string) => [...container.querySelectorAll('section')].find(node => node.querySelector('h2')?.textContent?.startsWith(title))!
const texts = (container:Element, where:string) => [...container.querySelectorAll(where)].map(node => node.textContent)
const agents = (state = 'normal') => (fixture('agent-registry.' + state).data as AgentRegistry).agents
const fact = (container:Element, name:string) => [...container.querySelectorAll('.facts div')].find(node => node.querySelector('dt')!.textContent === name)?.querySelector('dd')

// ------------------------------------------------------------------- FR-203

it('FR-203 the registry lists every agent under its stage with a page of its own, and tells built from not built', async () => {
  const page = await open('#/registry'), rows = [...page.main.querySelectorAll('tbody tr:has(td)')]
  expect(rows).toHaveLength(agents().length)
  expect(texts(page.main,'[scope=rowgroup]')).toEqual(['Drafting','Implementing','Reviewing','Checks in CI','Managers and assistant'])
  for (const {key,name,purpose,built} of agents()) {
    const row = rows.find(node => node.querySelector('a')!.textContent === name)!
    expect(row.querySelector('a')!.getAttribute('href')).toBe('#/registry/agents/' + key)
    expect(row.textContent).toContain(purpose)
    expect(row.children[1].textContent).toBe(built ? '● Built' : '◌ PLANNED')
  }
  expect(texts(page.main,'.card a')).toContain('What ran in each project →')
  await click(page.container.querySelector('[role=switch]'))                                            // planned things off
  expect(page.main.querySelectorAll('tbody tr:has(td)')).toHaveLength(agents().filter(agent => agent.built).length)
  expect(page.main.textContent).not.toContain('PLANNED')
  page.unmount()
})

it.each(agents().map(agent => [agent.key,agent] as const))('FR-203 the page of %s shows what the core says of it', async (key,agent) => {
  const page = await open('#/registry/agents/' + key)
  expect(page.container.querySelector('h1')!.textContent).toBe('Agent ' + key)
  const said = page.main.textContent!
  for (const held of [agent.name,agent.purpose,agent.rule,agent.source.description,agent.source.instruction,agent.source.entry,agent.provider]) if (held) expect(said).toContain(held)
  for (const [name,of] of [['Reads',agent.reads],['Writes',agent.writes],['Never sees',agent.never_sees]] as const) expect(texts(fact(page.main,name)!,'li')).toEqual(of)
  expect(texts(fact(page.main,'Tools')!,'li')).toEqual(agent.tools)
  for (const part of ['model','provider','tools','skills','use'] as const)
    if (agent.parts[part].reason) expect(said, part).toContain(agent.parts[part].reason!.replace(/^planned: /,''))
  if (agent.model.source) expect(fact(page.main,'Model')!.textContent).toContain('named by ' + agent.model.source)
  expect(fact(page.main,'Skills')!.textContent).toContain('◌ PLANNED')
  expect(texts(page.main,'.steps .command code')).toEqual(agent.steps.filter(step => step.command).map(step => step.command))
  page.unmount()
})

it('FR-203 FR-161 the use stands per model with its tokens and its cost; what is null is not known, never zero', async () => {
  const cells = async (key:string) => {
    const page = await open('#/registry/agents/' + key), found = texts(page.main,'.numbers tbody td')
    page.unmount()
    return found
  }
  expect(await cells('implementer')).toEqual(['claude-sonnet-5-5','2','41200','5300','1','0.31','1'])
  expect(await cells('reviewer')).toEqual(['gpt-5','1','9100','700','0','not known','1'])
  expect((await cells('general-manager'))[5]).toBe('< 0.01')
  expect(await cells('assistant')).toEqual([])
})

it('FR-203 "Propose a change" cannot be pressed, says why with the words of the core, and sends nothing', async () => {
  const page = await open('#/registry/agents/reviewer'), {change} = fixture('agent-registry.normal').data as AgentRegistry
  const control = button(page.container,'Propose a change')!
  expect(control.disabled).toBe(true)
  expect(document.getElementById(control.getAttribute('aria-describedby')!)!.textContent).toBe('✕ Unavailable · ' + change.reason)
  expect(card(page.main,'Change this agent').textContent).toContain(change.takes_effect)
  await click(control)
  expect(posts(page.calls)).toEqual([])
  page.unmount()
})

it('FR-161 an incomplete registry says why there is no use and no revision; a failed one is Unavailable with its reason', async () => {
  const partial = await open('#/registry',{'agent-registry':'partial'})
  expect(partial.main.textContent).toContain('Use · ✕ Unavailable · C:/work/beamcheck')
  expect(partial.main.textContent).toContain('Revision · ✕ Unavailable · the factory does not run from a checkout')
  partial.unmount()
  const error = await open('#/registry/agents/reviewer',{'agent-registry':'error'})
  expect(error.main.querySelector('[role=alert]')!.textContent).toContain('✕ Unavailable')
  expect(error.main.textContent).toContain('cannot be read: TOMLDecodeError')
  error.unmount()
})

it('FR-203 FR-167 the address of an agent is its own; an unknown one and a planned one that is hidden say so', async () => {
  const address = link({screen:'registry', agent:'reviewer', query:'?case=x'})
  expect(address).toBe('#/registry/agents/reviewer?case=x')
  expect(parse(address)).toEqual({screen:'registry', agent:'reviewer', query:'?case=x'})
  expect(parse('#/agents').screen).toBe('agents')                                                       // the screen of before
  const page = await open('#/registry/agents/nobody')
  expect(page.main.textContent).toContain('The registry holds no agent nobody')
  page.unmount()
  const planned = await open('#/registry/agents/architect')
  await click(planned.container.querySelector('[role=switch]'))
  expect(planned.main.textContent).toContain('Architect is not built yet')
  expect(planned.main.querySelector('.steps')).toBeNull()
  planned.unmount()
})

// ------------------------------------------------------------------- FR-204

const settings = (state:string) => fixture('settings.' + state).data as Settings

it.each(['normal','partial','empty','checking'])('FR-204 every connection of the state %s stands under its part with its state, what was found and its step', async state => {
  const page = await open('#/settings',{settings:state}), rows = texts(page.main,'.connections tbody tr')
  const {connections} = settings(state)
  expect(rows).toHaveLength(connections.length)
  const WORDS = {ok:'● OK', failed:'■ Failed', warning:'▲ Warning', off:'○ Off', not_visible:'◇ Not visible'}
  for (const one of connections) {
    const row = rows.find(text => text!.startsWith(WORDS[one.state] + one.name + (one.project ?? 'this machine')))
    expect(row, one.name).toContain(one.detail.replace(/T(\S+)Z/,' $1 UTC'))
    if (one.fix) expect(row).toContain('Next · ' + ('command' in one.fix ? '' : one.fix.action))
    if (one.fix && 'command' in one.fix) expect(row).toContain(one.fix.command)
  }
  page.unmount()
})

it('FR-204 what failed stands first, among the parts and in each part', async () => {
  const page = await open('#/settings',{settings:'partial'})
  expect(texts(page.main,'.card h2').slice(0,3)).toEqual(['Connections','This machine','Keys'])
  expect(card(page.main,'This machine').querySelector('tbody tr')!.textContent).toContain('■ Failedgitleaks')
  page.unmount()
})

it('FR-204 FR-161 a part nobody looked at yet is Unavailable with its reason, never OK, and says that a check runs', async () => {
  const page = await open('#/settings',{settings:'checking'})
  expect(card(page.main,'GitHub').textContent).toContain('✕ Unavailable · the first look at the environment runs now')
  expect(card(page.main,'GitHub').textContent).not.toContain('OK')
  expect(card(page.main,'Connections').textContent).toContain('A check runs now')
  expect(card(page.main,'Connections').textContent).toContain('Last checked · not yet')
  expect(button(page.container,'Check again')!.disabled).toBe(true)
  page.unmount()
})

it('FR-204 SR-055 what this server may not see is explained as neither missing nor OK; no key and no control but the check', async () => {
  const page = await open('#/settings')
  expect(card(page.main,'Connections').textContent).toContain('◇ Not visible This server may not look there, so it does not know. It means neither missing nor OK')
  expect(texts(page.main,'button').filter(text => text !== 'Copy')).toEqual(['?','Check again'])                   // the help of the page, and the check
  expect(page.main.querySelector('input,select,textarea')).toBeNull()
  page.unmount()
})

it.each([[true,''],[false,'No new check was started']])('FR-204 "Check again" is one GET that asks for a new look; running: %s', async (running,said) => {
  const page = await open('#/settings?case=normal',{},url => {
    const answer = fixtureFor(url)
    if (url.includes('refresh=1')) answer.data.checked.running = running
    return answer
  })
  await click(button(page.container,'Check again'))
  expect(page.calls.map(call => call.url).filter(url => url.includes('refresh'))).toEqual(['/v0/settings?case=normal&refresh=1'])
  expect(posts(page.calls)).toEqual([])
  expect(card(page.main,'Connections').textContent).toContain(said)
  expect(card(page.main,'Connections').textContent!.includes('No new check')).toBe(!running)
  page.unmount()
})

it('FR-204 a check that the server does not answer says so, and what was read stays', async () => {
  let stopped = false
  const page = await open('#/settings',{},url => { if (stopped) throw Error('Failed to fetch'); return fixtureFor(url) })
  stopped = true
  await click(button(page.container,'Check again'))
  expect(page.main.textContent).toContain('The local server does not answer.')
  expect(page.main.textContent).toContain('could not be read again')
  expect(page.main.querySelectorAll('.connections')).not.toHaveLength(0)
  page.unmount()
})

it('FR-161 settings the core refused are Unavailable with the step it names', async () => {
  const page = await open('#/settings',{},url => url.includes('/settings') ? failure('core_not_answered','the core ended with exit code 1',{command:'factory doctor'}) : fixtureFor(url))
  expect(page.main.querySelector('[role=alert]')!.textContent).toContain('✕ Unavailable')
  expect(texts(page.main,'.command code')).toEqual(['factory doctor'])
  page.unmount()
})
