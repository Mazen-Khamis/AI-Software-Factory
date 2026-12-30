// One smoke test per route (FR-167, ADR-0028): the address opens, says where one is, and the browser reports nothing, above all
// no refusal of the Content-Security-Policy.
import {readFileSync} from 'node:fs'
import {expect,test,type Page} from '@playwright/test'
import {PROJECT,WORKSPACE,nameOf,screens,unbuilt} from '../src/navigation'

const at = (prefix:string, first:string) => (screen:string) => prefix + (screen === first ? '' : '/' + screen)
const routes = [...new Set([
  '/', ...WORKSPACE.flatMap(section => section.screens).filter(screen => screen !== 'mission').map(at('','')),
  ...PROJECT.flatMap(section => section.screens).map(at('/projects/trusscalc','project')),
  '/settings', '/registry/agents/reviewer', '/inbox', '/projects/trusscalc/tasks/TASK-0002', '/projects/trusscalc/drafts/tasks/TASK-0003', '/projects/trusscalc/engineering/tasks/TASK-0002',
  '/projects/trusscalc/graph', '/projects/trusscalc/traceability', '/decisions/views/history'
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
  const last = route === '/settings' ? 'connections' : route.split('/').at(-1)!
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
  await page.goto('/#/quick-tasks')
  await page.locator('main .availability .mark').hover()
  await expect(page.getByRole('tooltip')).toBeVisible()
  if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS + '/tooltip-dark.png'})
  expect(problems).toEqual([])
})

const NETWORK = '/#/projects/trusscalc/network', RUN = 'run.RUN-20261201T091502Z-3f9a0c'
const FIXTURES = '../../../../docs/03-architecture/spec/command-center/fixtures/'

test('ADR-0028 FR-202 the network is drawn under the policy of the server, by a script that no other screen loads', async ({page}) => {
  const problems = heard(page), scripts = new Set<string>()
  page.on('request',request => { if (request.resourceType() === 'script') scripts.add(request.url().split('/').at(-1)!.replace(/-[\w-]{8}\.js$/,'')) })
  await page.goto('/#/projects/trusscalc/engineering')
  await expect(page.locator('.chain').first()).toBeVisible()
  expect([...scripts]).toEqual(['index'])
  await page.goto(NETWORK)
  await expect(page.locator('.drawing canvas').first()).toBeVisible()
  expect([...scripts]).toEqual(['index','graph-drawing'])
  expect(problems).toEqual([])
})

test('FR-202 FR-167 a click in the drawing opens its node; the views, a reload and back keep the choice; the buttons move it', async ({page}) => {
  const problems = heard(page), drawing = page.locator('.drawing'), title = page.locator('.inspector h3')
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.setViewportSize({width:1440, height:1400})
  await page.goto(NETWORK)
  await expect(drawing.locator('canvas').first()).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const first = await drawing.screenshot()
  await page.reload()
  await expect(drawing.locator('canvas').first()).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  expect(first.equals(await drawing.screenshot())).toBe(true)
  await page.getByRole('button',{name:'Zoom in'}).press('Enter')
  expect(first.equals(await drawing.screenshot())).toBe(false)
  await page.getByText('The same as a list').click()
  await page.locator('.layers').getByRole('link',{name:'Run 3f9a0c'}).first().press('Enter')
  await expect(title).toContainText('Run')
  await page.locator('nav').getByRole('link',{name:'Impact'}).click()
  await page.reload()
  await expect(title).toContainText('RUN-20261201T091502Z-3f9a0c')
  await expect(page.locator('nav [aria-current=true].button')).toHaveText('Impact')
  await page.goBack()
  await expect(page.locator('nav [aria-current=true].button')).toHaveText('Overview')
  const box = (await drawing.boundingBox())!
  await expect(async () => {                                 // the second requirement stands in the middle of the first row
    await page.mouse.click(box.x + box.width / 2,box.y + 52)
    await expect(title).toContainText('REQ-0002',{timeout:500})
  }).toPass()
  expect(problems).toEqual([])
})

test('FR-202 pictures of the views, the inspector and a network of many records', async ({page}) => {
  await page.emulateMedia({reducedMotion:'reduce'})
  const many = JSON.parse(readFileSync(FIXTURES + 'network.normal.json','utf-8')), run = many.data.nodes.find((node:{id:string}) => node.id === RUN)
  for (let index = 0; index < 120; index++) {
    const id = 'run.RUN-20261203T080000Z-' + String(index).padStart(6,'0')
    many.data.nodes.push({...run, id, ref:id.slice(4), focus:[id,'task.TASK-0002'], impact:[id]})
    many.data.edges.push({...many.data.edges[0], from:'task.TASK-0002', to:id, kind:'worked_on_by'})
  }
  for (const [name,address,answer] of [['network','',undefined], ['network-impact','/nodes/' + RUN + '/views/impact',undefined], ['network-change','/nodes/change.bddba521e41ade26bd019afe1ad48f194d6a66cf/views/focus',undefined],
    ['network-many','',many], ['network-empty','',JSON.parse(readFileSync(FIXTURES + 'network.empty.json','utf-8'))]] as const) {
    await page.unrouteAll()
    if (answer) await page.route('**/v0/projects/trusscalc/network',route => route.fulfill({contentType:'application/json', body:JSON.stringify(answer)}))
    await page.setViewportSize({width:1440, height:1000})
    await page.goto('/?' + name + NETWORK.slice(1) + address)
    await expect(page.locator('main')).not.toContainText('Loading')
    if (name !== 'network-empty') await expect(page.locator('.drawing canvas').first()).toBeVisible()
    if (process.env.SHOTS) for (const theme of ['dark','light']) {
      if (theme === 'light') await page.getByRole('button',{name:'Light theme'}).click()
      await page.screenshot({path:`${process.env.SHOTS}/${name}-${theme}.png`})
    }
  }
})

for (const [width,height] of [[1366,768],[1920,1080]]) test(`FR-202 the network with a chosen node fits ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height})
  await page.goto(NETWORK + '/nodes/review.REV-20261201T095200Z-5e6f7a')
  await expect(page.locator('.drawing canvas').first()).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  if (process.env.SHOTS) await page.screenshot({path:`${process.env.SHOTS}/network-${width}-dark.png`})
})

test('FR-160 the help of a screen opens beside it, follows it and closes with Escape', async ({page}) => {
  const problems = heard(page), help = page.getByRole('button',{name:'Help for this screen'}), dock = page.getByRole('complementary',{name:'Help'})
  for (const [width,height] of [[1366,768],[1920,1080]]) {
    await page.setViewportSize({width,height})
    await page.goto('/#/')
    await help.press('Enter')
    await expect(dock).toBeFocused()
    await expect(page.locator('main')).not.toContainText('Loading')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (process.env.SHOTS) await page.screenshot({path:`${process.env.SHOTS}/help-${width}-dark.png`})
    await page.locator('.side nav').getByRole('link',{name:'Inbox'}).click()
    await expect(dock.getByRole('heading',{level:2}).first()).toHaveText('Inbox')
    await dock.getByLabel('Question').press('Escape')
    await expect(dock).toBeHidden()
    await expect(help).toBeFocused()
  }
  expect(problems).toEqual([])
})

test('FR-201 the memory is drawn at the same place at every load; the buttons move in it and a choice is read beside it', async ({page}) => {
  const problems = heard(page)
  await page.emulateMedia({reducedMotion:'reduce'})
  const drawing = page.locator('.explorer .drawing'), open = async () => {
    await page.goto('/#/')
    await expect(drawing.locator('canvas').first()).toBeVisible()
    await page.evaluate(() => document.fonts.ready)
  }
  await page.setViewportSize({width:1440, height:3600})                 // no bar over the picture
  await open()
  const first = await drawing.screenshot()
  await page.reload()
  await open()
  expect(first.equals(await drawing.screenshot())).toBe(true)
  await page.getByRole('button',{name:'Zoom in'}).press('Enter')
  await page.getByRole('button',{name:'Move up'}).click()
  expect(first.equals(await drawing.screenshot())).toBe(false)
  await page.getByText('The same as a list').click()
  await page.getByRole('button',{name:'REQ-0002'}).press('Enter')
  await expect(page.locator('.explorer h3')).toHaveText('○ Requirement')
  if (process.env.SHOTS) for (const theme of ['dark','light']) {
    if (theme === 'light') await page.getByRole('button',{name:'Light theme'}).click()
    await page.locator('section').filter({has:page.locator('.explorer')}).screenshot({path:`${process.env.SHOTS}/memory-chosen-${theme}.png`})
  }
  expect(problems).toEqual([])
})

test('FR-161 a workspace the core cannot answer for says Unavailable, and one that is not complete says what is missing', async ({page}) => {
  const answers = '../../../../docs/03-architecture/spec/command-center/fixtures/'
  for (const [name,body] of [['partial',readFileSync(answers + 'memory.partial.json','utf-8')],['stopped',undefined]] as const) {
    await page.unrouteAll()
    await page.setViewportSize({width:1440, height:900})
    await page.route(name === 'partial' ? '**/v0/memory' : /\/v0\/(?!events)/,route => body ? route.fulfill({contentType:'application/json', body}) : route.abort())
    await page.goto('/?' + name + '#/')
    await expect(page.locator('main')).toContainText(name === 'partial' ? 'Not complete' : 'Unavailable')
    await expect(page.locator('main')).not.toContainText('Loading')
    if (process.env.SHOTS) {
      await page.setViewportSize({width:1440, height:Math.max(900,await page.evaluate(() => document.documentElement.scrollHeight))})
      await page.screenshot({path:`${process.env.SHOTS}/overview-${name}-dark.png`})
    }
  }
})

test('FR-203 the page of an agent survives a reload and back; the keyboard reaches it from the list', async ({page}) => {
  const problems = heard(page)
  await page.goto('/#/registry')
  await page.locator('main').getByRole('link',{name:'General Manager',exact:true}).press('Enter')
  await expect(page.locator('h1')).toHaveText('Agent general-manager')
  await page.reload()
  await expect(page.getByText('Use per model')).toBeVisible()
  await expect(page.getByRole('button',{name:'Propose a change'})).toBeDisabled()
  await page.goBack()
  await expect(page.locator('h1')).toHaveText('Agent Registry')
  expect(problems).toEqual([])
})

test('FR-204 FR-161 the settings with problems, and an agent that is not built', async ({page}) => {
  for (const [name,address] of [['settings-partial','/settings?case=partial'],['settings-checking','/settings?case=checking'],['agent-planned','/registry/agents/architect']]) {
    await page.setViewportSize({width:1366, height:768})
    await page.goto('/#' + address)
    await expect(page.locator('main')).toContainText(name === 'settings-partial' ? 'Failed' : name === 'settings-checking' ? 'A check runs now' : 'PLANNED')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (process.env.SHOTS) {
      await page.setViewportSize({width:1366, height:Math.max(768,await page.evaluate(() => document.documentElement.scrollHeight))})
      await page.screenshot({path:`${process.env.SHOTS}/${name}-dark.png`})
    }
  }
})

for (const [width,height] of [[1366,768],[1920,1080]]) test(`FR-167 the overview fits ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height})
  await page.goto('/#/')
  await expect(page.locator('.explorer canvas').first()).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  if (process.env.SHOTS) await page.screenshot({path:`${process.env.SHOTS}/window-${width}-dark.png`})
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

// The answers of the mock with another case of the conversation; `case` as in the fixtures of the contract.
const conversationOf = (page:Page, name:string) => page.route('**/v0/**/manager',route => route.fulfill({contentType:'application/json',
  body:readFileSync('../../../../docs/03-architecture/spec/command-center/fixtures/conversation.' + name + '.json','utf-8')}))
async function picture(page:Page, name:string) {
  if (!process.env.SHOTS) return
  await page.setViewportSize({width:1440, height:Math.max(900,await page.evaluate(() => document.documentElement.scrollHeight))})
  await page.screenshot({path:`${process.env.SHOTS}/${name}.png`, animations:'disabled'})
}

test('FR-197 the four suggested questions of the General Manager are answered in the browser', async ({page}) => {
  const problems = heard(page)
  await page.route('**/v0/manager',route => route.fulfill({contentType:'application/json',
    body:readFileSync('../../../../docs/03-architecture/spec/command-center/fixtures/conversation.empty.json','utf-8')}))
  await page.goto('/#/')
  await page.getByRole('link',{name:'Ask General Manager'}).click()
  const log = page.getByRole('log')
  for (const [question,answer] of [['What waits for me?','Two things wait for you'],['What should we focus on?','First the change of'],
    ['Give me an overview of the workspace.','beamcheck is restricted'],['I want to create a project.','I prepared an open project']]) {
    await page.getByRole('button',{name:question}).click()
    await expect(log).toContainText(answer)
    await expect(page.getByRole('textbox',{name:'Question to the General Manager'})).toBeFocused()
  }
  expect(problems).toEqual([])
})

test('FR-198 FR-199 a prepared intent opens the ordinary dialog; one that is over offers none', async ({page}) => {
  const problems = heard(page)
  await page.goto('/#/projects/trusscalc')
  await page.getByRole('button',{name:'Open: Submit intent'}).click()
  await expect(page.getByRole('dialog')).toContainText('Print the member forces as a table')
  if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS + '/prepared-dialog-dark.png'})
  await page.keyboard.press('Escape')
  await conversationOf(page,'prepared')
  await page.goto('/?prepared#/general-manager')
  await page.getByText('No longer open · 3').click()
  await expect(page.getByRole('article',{name:'Start the plan'}).getByRole('button')).toHaveCount(0)
  await picture(page,'general-manager-prepared-dark')
  expect(problems).toEqual([])
})

test('FR-161 SR-060 a manager that does not answer says why', async ({page}) => {
  const problems = heard(page)
  await conversationOf(page,'unconfigured')
  await page.goto('/#/general-manager')
  await expect(page.locator('main')).toContainText('FACTORY_ASSISTANT_API_KEY')
  await picture(page,'general-manager-no-key-dark')
  await page.unrouteAll()
  await conversationOf(page,'failed')
  await page.goto('/?failed#/general-manager')
  await expect(page.getByRole('button',{name:'Ask again'})).toBeVisible()
  await picture(page,'general-manager-failed-dark')
  await page.unrouteAll()
  await page.goto('/?closed#/projects/beamcheck')
  await expect(page.locator('.conversation')).toContainText('it reads only a project that is')
  await page.locator('.conversation').screenshot(process.env.SHOTS ? {path:process.env.SHOTS + '/operations-manager-refused-dark.png'} : {})
  expect(problems).toEqual([])
})

test('FR-200 SR-058 a prepared project opens its form, and the answer is the command for the terminal', async ({page}) => {
  const problems = heard(page)
  await page.goto('/#/general-manager')
  await page.getByRole('link',{name:'Open: Create a project'}).click()
  await expect(page.getByRole('textbox',{name:'Name'})).toHaveValue('plates')
  await picture(page,'new-project-prepared-dark')
  const create = page.getByRole('button',{name:'Create a project'}), dialog = page.getByRole('dialog')
  await create.click()
  if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS + '/new-project-dialog-dark.png'})
  await dialog.getByRole('button',{name:'Create a project'}).click()
  await expect(dialog).toContainText('Run this in your terminal')
  if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS + '/new-project-terminal-dark.png'})
  await dialog.getByRole('button',{name:'Close'}).click()
  await page.getByRole('button',{name:'Light theme'}).click()
  await picture(page,'new-project-terminal-light')
  for (const name of ['failed','normal']) {
    await page.route('**/v0/new-projects/**',route => route.fulfill({contentType:'application/json',
      body:readFileSync('../../../../docs/03-architecture/spec/command-center/fixtures/action.' + name + '.project-create.json','utf-8')}))
    await create.click()
    await dialog.getByRole('button',{name:'Create a project'}).click()
    await expect(dialog).toContainText(name === 'failed' ? 'A step did not finish' : 'Created')
    if (process.env.SHOTS) await page.screenshot({path:`${process.env.SHOTS}/new-project-${name}-light.png`})
    await dialog.getByRole('button',{name:'Close'}).click()
  }
  expect(problems.filter(text => !text.includes('409')), 'the browser names the refusal of the core, and nothing else').toEqual([])
})
