// Run in a keyless container against factory serve --mock --port 8135.
import {chromium} from 'playwright'
import assert from 'node:assert/strict'
import {test} from 'node:test'

const base = 'http://127.0.0.1:8135/next?mode=preview#/new'

test('FR-164 IR-028 switching modes drops a pending draft and never submits it', async context => {
  const browser = await chromium.launch()
  context.after(() => browser.close())
  const page = await browser.newPage()
  const writes = []
  await page.route('**/*',route => {
    if (route.request().method() === 'GET') return route.continue()
    writes.push(route.request().method())
    return route.abort()
  })
  await page.goto(base)
  const input = page.locator('main textarea')
  await input.fill('Let readers save a report')
  await page.getByText('Simulate · Draft a task').click()
  await page.getByText('Switch to live').click()
  await page.getByText('Switch to preview').waitFor()
  assert.equal(await input.inputValue(),'')
  await page.getByText('Switch to preview').click()
  await page.getByText('Simulate · Draft a task').waitFor()
  assert.equal(await input.inputValue(),'')
  assert.deepEqual(writes,[])
})

test('FR-179 SR-006 preview completes a draft with explicit simulated confirmations', async context => {
  const browser = await chromium.launch()
  context.after(() => browser.close())
  const page = await browser.newPage()
  const confirmations = []
  const requests = []
  await page.route('**/v0/**', route => {
    requests.push(route.request().method())
    return route.abort()
  })
  page.on('dialog',dialog => {
    confirmations.push(dialog.message().startsWith('Preview only'))
    return dialog.accept()
  })
  await page.goto(base)
  const input = page.locator('main textarea')
  await input.fill('Let readers save a report')
  await page.getByText('Simulate · Draft a task').click()
  await page.getByText('Your answer').waitFor()
  await input.fill('A reader downloads a PDF')
  for (const label of ['Prepare draft','Approve draft','Run task','Approve change','Merge change'])
    await page.getByText('Simulate · ' + label).click()
  await page.getByText('Change merged',{exact:true}).waitFor()
  assert.deepEqual(confirmations,[true,true,true])
  assert.deepEqual(requests,[])
})
