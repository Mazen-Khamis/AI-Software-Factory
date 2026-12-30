// One smoke test per route (FR-167, ADR-0028): the address opens, says where one is, and the browser reports nothing, above all
// no refusal of the Content-Security-Policy.
import {readFileSync} from 'node:fs'
import {expect,test,type Page} from '@playwright/test'
import {PROJECT,WORKSPACE,nameOf,screens,unbuilt} from '../src/navigation'

const at = (prefix:string, first:string) => (screen:string) => prefix + (screen === first ? '' : '/' + screen)
const routes = [...new Set([
  '/', ...WORKSPACE.flatMap(section => section.screens).filter(screen => screen !== 'mission').map(at('','')),
  ...PROJECT.flatMap(section => section.screens).map(at('/projects/trusscalc','project')),
  '/settings', '/inbox', '/projects/trusscalc/tasks/TASK-0002', '/projects/trusscalc/drafts/tasks/TASK-0003', '/projects/trusscalc/engineering/tasks/TASK-0002'
])]

function heard(page:Page) {
  const problems:string[] = []
  page.on('pageerror',error => problems.push(error.message))
  page.on('console',message => { if (message.type() === 'error') problems.push(message.text()) })
  return problems
}

for (const route of routes) test('FR-167 ' + route, async ({page}) => {
  const problems = heard(page)
  await page.goto('/#' + route)
  await expect(page.locator('h1')).not.toHaveText('Page not available')
  await expect(page.locator('main')).not.toContainText('Loading')
  await expect(page.locator('.side nav [aria-current=page]')).toHaveCount(1)
  const last = route.split('/').at(-1)!
  if (unbuilt[last]) await expect(page.locator('main')).toContainText(unbuilt[last].decision ? 'Pending decision' : 'PLANNED')
  else if (screens[last]) await expect(page.locator('h1')).toHaveText(nameOf(last,route.startsWith('/projects/') ? 'trusscalc' : undefined)!)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'nothing is wider than the window').toBe(true)
  const name = process.env.SHOTS + '/' + (route.slice(1).replaceAll('/','-') || 'overview')
  if (process.env.SHOTS) {                                   // a window as high as the page: its bars stay at the edges
    await page.setViewportSize({width:1440, height:Math.max(900,await page.evaluate(() => document.documentElement.scrollHeight))})
    await page.screenshot({path:name + '-dark.png'})
  }
  await page.getByRole('button',{name:'Light theme'}).click()
  if (process.env.SHOTS) await page.screenshot({path:name + '-light.png', animations:'disabled'})
  expect(problems).toEqual([])
})

test('FR-167 a click, a reload and back keep the address and the screen', async ({page}) => {
  const problems = heard(page)
  await page.goto('/#/projects/trusscalc')
  await page.locator('.side nav').getByRole('link',{name:'Engineering'}).click()
  await expect(page.locator('h1')).toHaveText('Engineering')
  await page.reload()
  await expect(page.locator('h1')).toHaveText('Engineering')
  await page.goBack()
  await expect(page.locator('h1')).toHaveText('Project trusscalc')
  expect(problems).toEqual([])
})

test('FR-174 QR-024 the dialog and a tooltip open under the policy of the server; the keyboard stays in the dialog', async ({page}) => {
  const problems = heard(page)
  await page.goto('/#/projects/trusscalc')
  await page.getByRole('button',{name:'Start a run'}).first().click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  for (let press = 0; press < 6; press++) {
    await page.keyboard.press('Tab')
    expect(await dialog.evaluate(node => node.contains(document.activeElement))).toBe(true)
  }
  if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS + '/dialog-dark.png'})
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await page.goto('/#/general-manager')
  await page.locator('main .availability .mark').hover()
  await expect(page.getByRole('tooltip')).toBeVisible()
  if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS + '/tooltip-dark.png'})
  expect(problems).toEqual([])
})

test('ADR-0028 the graph is drawn under the policy of the server, by a script that no other screen loads', async ({page}) => {
  const problems = heard(page), scripts = new Set<string>()
  page.on('request',request => { if (request.resourceType() === 'script') scripts.add(request.url().split('/').at(-1)!.replace(/-[\w-]{8}\.js$/,'')) })
  await page.goto('/#/projects/trusscalc/engineering')
  await expect(page.locator('.chain').first()).toBeVisible()
  expect([...scripts]).toEqual(['index'])
  await page.goto('/#/projects/trusscalc/graph')
  await expect(page.locator('.drawing canvas').first()).toBeVisible()
  expect([...scripts]).toEqual(['index','graph-drawing'])
  for (const name of ['Focus','Impact']) {
    await page.getByRole('row').filter({hasText:'code'}).first().getByRole('button').click()
    await page.getByRole('button',{name}).click()
    await expect(page.locator('.drawing canvas').first()).toBeVisible()
    if (process.env.SHOTS) for (const theme of ['dark','light']) {
      await page.locator('.drawing').screenshot({path:`${process.env.SHOTS}/graph-${name.toLowerCase()}-${theme}.png`})
      await page.getByRole('button',{name:theme === 'dark' ? 'Light theme' : 'Dark theme'}).click()
    }
  }
  expect(problems).toEqual([])
})

test('ADR-0028 the chart of the runs is drawn under the policy of the server, and its tooltip too', async ({page}) => {
  const problems = heard(page)
  await page.goto('/#/projects/trusscalc/operations')
  const chart = page.locator('.drawing canvas')
  await expect(chart.first()).toBeVisible()
  await chart.first().scrollIntoViewIfNeeded()
  await chart.first().hover()
  if (process.env.SHOTS) await page.locator('.drawing').screenshot({path:process.env.SHOTS + '/chart-tooltip-dark.png'})
  expect(problems).toEqual([])
})

test('#149 the open runs, with the answers of the live fixtures in place of the mock\'s', async ({page}) => {
  const problems = heard(page)
  for (const [address,fixture] of [['projects/trusscalc','project.live'],['projects/trusscalc/workflow','workflow.live'],['jobs/*','job.running']])
    await page.route('**/v0/' + address,route => route.fulfill({contentType:'application/json',
      body:readFileSync('../../../../docs/03-architecture/spec/command-center/fixtures/' + fixture + '.json','utf-8')}))
  await page.setViewportSize({width:1440,height:2000})
  await page.emulateMedia({reducedMotion:'reduce'})                    // no picture in the middle of a change of colour
  await page.goto('/#/projects/trusscalc/operations')
  await expect(page.getByText('◇ Queued').first()).toBeVisible()
  if (process.env.SHOTS) for (const theme of ['dark','light']) {
    if (theme === 'light') await page.getByRole('button',{name:'Light theme'}).click()
    await page.screenshot({path:process.env.SHOTS + `/operations-live-${theme}.png`})
  }
  expect(problems).toEqual([])
})
