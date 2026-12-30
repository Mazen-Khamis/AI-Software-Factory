// The help of a screen (FR-160, FR-170): a text for every screen, and the dock that shows it beside the screen.
import {act} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {App} from './App'
import {button,click,fixtureFor,posts,render,serve,type} from './harness'
import {NO_SCREEN,helpTexts} from './help-texts'
import {PROJECT,WORKSPACE,screens,unbuilt} from './navigation'

beforeEach(() => { vi.stubGlobal('EventSource', class { close() {} }) })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = ''; location.hash = '' })

async function open(hash:string) {
  const calls = serve(url => fixtureFor(url))
  location.hash = hash
  const page = await render(<App/>)
  return {...page, calls, dock:page.container.querySelector<HTMLElement>('aside.dock')!, help:page.container.querySelector<HTMLElement>('.title [aria-label="Help for this screen"]')!}
}
const go = (hash:string) => act(async () => { location.hash = hash; window.dispatchEvent(new HashChangeEvent('hashchange')); window.dispatchEvent(new PopStateEvent('popstate')) })
const press = (key:string) => act(async () => { document.activeElement!.dispatchEvent(new KeyboardEvent('keydown',{key, bubbles:true, cancelable:true})) })
const said = (dock:Element) => [...dock.querySelectorAll('.about p')].map(node => node.textContent)

const every = [...new Set([...Object.keys(screens), ...Object.keys(unbuilt), ...[...WORKSPACE,...PROJECT].flatMap(section => section.screens)])]

it.each(every)('FR-160 the screen %s has a help of two to four sentences that promises nothing', screen => {
  const text = helpTexts[screen]
  expect(text?.length).toBeGreaterThanOrEqual(2)
  expect(text.join(' ').split(/\.(?: |$)/).filter(Boolean).length).toBeLessThanOrEqual(4)
  expect(text.join(' ')).not.toMatch(/\bwill\b|\bsoon\b/)
  expect(text[0].includes('is planned')).toBe(Object.hasOwn(unbuilt,screen))
})

it('FR-160 there is no help for a screen that does not exist', () => {
  expect(Object.keys(helpTexts).sort()).toEqual(every.sort())
})

it('FR-160 FR-170 the help opens beside the screen with its name, its text and the question, and follows the screen', async () => {
  const page = await open('#/')
  expect(button(page.container,'Ask the assistant')).toBeNull()
  expect([page.dock.hidden,page.help.getAttribute('aria-expanded'),page.help.getAttribute('aria-controls')]).toEqual([true,'false',page.dock.id])
  await click(page.help)
  expect([page.dock.hidden,page.help.getAttribute('aria-expanded')]).toEqual([false,'true'])
  expect(page.dock.querySelector('h2')!.textContent).toBe('Overview')
  expect(said(page.dock)).toEqual(helpTexts.mission)
  expect(posts(page.calls)).toEqual([])                                   // the text needs neither a request nor a key
  await type(page.dock.querySelector('textarea')!,'What waits?')
  await go('#/projects/trusscalc/plans')
  expect(page.dock.querySelector('h2')!.textContent).toBe('Plans')
  expect(said(page.dock)).toEqual(helpTexts.plans)
  expect(page.dock.querySelector('textarea')!.value).toBe('What waits?')
  await click(button(page.dock,'Ask')!)
  expect(JSON.parse(posts(page.calls)[0].init!.body as string)).toMatchObject({question:'What waits?', view:'#/projects/trusscalc/plans'})
  page.unmount()
})

it('QR-024 Escape closes the help and gives the focus back, but takes it from nothing outside the help', async () => {
  const page = await open('#/')
  await click(page.help)
  expect(document.activeElement).toBe(page.dock)
  await press('Escape')
  expect(page.dock.hidden).toBe(true)
  expect(document.activeElement).toBe(page.help)
  await click(page.help)
  const elsewhere = page.container.querySelector<HTMLElement>('.brand')!
  elsewhere.focus()
  await press('Escape')
  expect(page.dock.hidden).toBe(true)
  expect(document.activeElement).toBe(elsewhere)
  page.unmount()
})

it('FR-161 the help says that a planned screen is planned, and nothing of it while "Show planned" is off', async () => {
  const page = await open('#/quick-tasks')
  await click(page.help)
  expect(said(page.dock)).toEqual(helpTexts['quick-tasks'])
  await click(button(page.container,'◉ Show planned')!)
  expect(said(page.dock)).toEqual(NO_SCREEN)
  page.unmount()
})
