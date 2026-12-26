// Layout in narrow columns (skill command-center-ui): a button and a command never break inside a word, an identifier
// wraps only after its separators. happy-dom applies the stylesheet of the page, it does not lay out.
import {readFileSync} from 'node:fs'
import {afterEach,expect,it,vi} from 'vitest'
import {click,render} from './harness'
import {operations} from './actions'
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

it('#154 FR-167 a command names its shell, and two forms have a copy button each', async () => {
  const copied:string[] = []
  vi.stubGlobal('navigator',{clipboard:{writeText:async (text:string) => { copied.push(text) }}})
  const cmd = 'factory inbox --project "C:\\cost$"', powershell = "factory inbox --project 'C:\\cost$'"
  const one = await render(<Command text="factory inbox"/>)
  expect([...one.container.querySelectorAll('.command small')].map(node => node.textContent)).toEqual(['cmd and PowerShell'])
  one.unmount()
  const two = await render(<Command text={cmd} powershell={powershell}/>)
  expect([...two.container.querySelectorAll('.command')].map(node => [node.querySelector('small')!.textContent, node.querySelector('code')!.textContent]))
    .toEqual([['cmd',cmd],['PowerShell',powershell]])
  for (const button of two.container.querySelectorAll<HTMLButtonElement>('.command button')) await click(button)
  expect(copied).toEqual([cmd,powershell])
  two.unmount()
  const meta = document.createElement('meta')                             // the server says it where the shell is another
  meta.name = 'factory-shell'
  meta.content = 'bash'
  document.head.append(meta)
  const elsewhere = await render(<Command text="factory inbox"/>)
  expect(elsewhere.container.querySelector('.command small')!.textContent).toBe('bash')
  elsewhere.unmount()
  meta.remove()
  vi.unstubAllGlobals()
})

it('#154 FR-174 an identifier that is none adds no second command to the command of a dialog', () => {
  const hostile = 'RUN-1" & echo pwned; $(echo pwned)\n`x`'
  const ids = {project:hostile, task:hostile, run:hostile, plan:hostile, blocker:hostile, head:hostile}
  for (const [name,operation] of Object.entries(operations)) {
    const shown = operation.command(ids)
    expect(shown, name).not.toContain('pwned')
    expect(shown.replace(/"[^"]*"/g,''), name).not.toMatch(/[&;$`|\n]/)
  }
})

it('FR-167 an identifier offers a break after each separator and keeps its text', async () => {
  const page = await render(<Value of="RUN-20261202T140733Z-a81c27"/>)
  expect(page.container.querySelectorAll('wbr')).toHaveLength(2)
  expect(page.text()).toBe('RUN-20261202T140733Z-a81c27')
  page.unmount()
})
