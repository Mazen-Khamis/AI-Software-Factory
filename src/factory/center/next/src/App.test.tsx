import {it,expect,vi} from 'vitest'
import {renderToStaticMarkup as render} from 'react-dom/server'
import {readFileSync} from 'node:fs'
import {screens,View} from './App'
import {Proposals} from './Overview'
import {actions,simulate,type Step} from './future/api'
import {readFactory,watch,type Picture} from './data'
import {Studio} from './Studio'

const folder = '../../../../docs/03-architecture/spec/command-center/'
function fixture(name:string) {
  return JSON.parse(readFileSync(folder + 'fixtures/' + name + '.json','utf8'))
}

for (const screen of Object.keys(screens)) {
  it.each(['normal','empty','loading','partial','error'])('FR-167 QR-024 ' + screen + ' %s',state => {
    const picture:Picture|undefined = state === 'loading' ? undefined : {
      overview:fixture('overview.' + state), portfolio:undefined, proposals:undefined, derived:fixture('overview.' + state).derived,
      inbox:fixture('inbox.' + (state === 'partial' ? 'warning' : state)).data
    }
    const error = state === 'error' ? fixture('overview.error').error.text : undefined
    expect(render(<View {...{screen,picture,error}} preview query="" revision={0}/>)).toBeTruthy()
  })
}

it('IR-025 FR-164 loads only server answers',async () => {
  const fetch = vi.fn(async (url:string) => ({ok:true,json:() => fixture(url.slice(4) + '.normal')}))
  vi.stubGlobal('fetch',fetch)
  const picture = await readFactory('',new AbortController().signal)
  expect(picture.overview?.data).toEqual(fixture('overview.normal').data)
  vi.unstubAllGlobals()
})

it('IR-026 refreshes on events and reconnect and closes the stream',() => {
  const close = vi.fn()
  const refresh = vi.fn()
  const stream = {onmessage:vi.fn(),onopen:vi.fn(),onerror:vi.fn(),close}
  vi.stubGlobal('EventSource',class {constructor(){return stream}})
  const stop = watch(refresh,vi.fn())
  stream.onmessage()
  stream.onerror()
  stream.onopen()
  stop()
  expect(refresh).toHaveBeenCalledTimes(2)
  expect(close).toHaveBeenCalledOnce()
  vi.unstubAllGlobals()
})

it('FR-164 discarding preview cancels work without submitting',async () => {
  const fetch = vi.fn()
  vi.stubGlobal('fetch',fetch)
  const controller = new AbortController()
  const pending = simulate('merge',{task:'TASK-0004',text:''},controller.signal)
  controller.abort()
  await expect(pending).rejects.toMatchObject({name:'AbortError'})
  expect(fetch).not.toHaveBeenCalled()
  vi.unstubAllGlobals()
})

it('FR-189 IR-034 the proposals of the General Manager are ranked with reason, evidence and commands, dismissal as a command',() => {
  const normal = fixture('proposals.normal').data
  const page = render(<Proposals data={normal}/>)
  expect(page).toContain(normal.proposals[0].reason)
  expect(page).toContain(normal.proposals[0].evidence[0].ref)
  expect(page).toContain('factory gm dismiss ' + normal.proposals[0].id)
  expect(page.indexOf(normal.proposals[0].fact)).toBeLessThan(page.indexOf(normal.proposals[1].fact))
  expect(render(<Proposals data={normal} project="beamcheck"/>)).not.toContain(normal.proposals[0].fact)
  expect(render(<Proposals data={fixture('proposals.empty').data}/>)).toContain('No open proposal')
  expect(render(<Proposals/>)).toContain('not available')
})

it('IR-028 previews and live commands are distinct',() => {
  expect(render(<Studio preview/>)).toContain('Simulate · Draft a task')
  expect(render(<Studio preview={false}/>)).not.toContain('Simulate')
})

it('FR-179 preview follows the transition table in future-api.md',async () => {
  const spec = readFileSync(folder + 'future-api.md','utf8')
  const schemas = spec.split('\n').filter(line => line.startsWith('{')).map(line => JSON.parse(line))
  vi.useFakeTimers()
  for (const step of Object.keys(actions) as Step[]) {
    if (step === 'done') continue
    const body = {task:'TASK-0004',text:'Example'}
    expect(Object.keys(body)).toEqual(schemas[0].required)
    const pending = simulate(step,body,new AbortController().signal)
    await vi.runAllTimersAsync()
    const result = await pending
    expect(Object.keys(result)).toEqual(schemas[1].required)
    expect(schemas[1].properties.next.enum).toContain(result.next)
    expect(spec.split('\n').find(row => row.startsWith('| ' + step + ' |'))).toMatch(result.next + ' |')
  }
  vi.useRealTimers()
})
