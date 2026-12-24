// Layout in narrow columns (skill command-center-ui): a button and a command never break inside a word, an identifier
// wraps only after its separators. happy-dom applies the stylesheet of the page, it does not lay out.
import {readFileSync} from 'node:fs'
import {afterEach,expect,it,vi} from 'vitest'
import {render} from './harness'
import {Command,Value} from './shared'

afterEach(() => { vi.unstubAllGlobals(); document.head.innerHTML = ''; document.body.innerHTML = '' })

it('FR-167 a copy button does not wrap and a command breaks a word only where it cannot fit on a line', async () => {
  const style = document.createElement('style')
  style.textContent = readFileSync('src/style.css','utf8')
  document.head.append(style)
  const page = await render(<Command text="factory decide BLK-20261203T082655Z-d4410f retry --note &quot;<note>&quot;"/>)
  expect(getComputedStyle(page.container.querySelector('.command button')!).whiteSpace).toBe('nowrap')
  expect(getComputedStyle(document.body).overflowWrap).toBe('break-word')
  page.unmount()
})

it('FR-167 an identifier offers a break after each separator and keeps its text', async () => {
  const page = await render(<Value of="RUN-20261202T140733Z-a81c27"/>)
  expect(page.container.querySelectorAll('wbr')).toHaveLength(2)
  expect(page.text()).toBe('RUN-20261202T140733Z-a81c27')
  page.unmount()
})
