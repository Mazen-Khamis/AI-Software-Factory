import {afterEach,expect,it,vi} from 'vitest'
import {JOB_INTERVAL,followJob,isStarted,post,watch} from './data'
import {link,parse} from './route'
import {operations} from './actions'
import {fixture,header,serve} from './harness'

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

it('FR-167 every address survives a round trip and keeps its format', () => {
  for (const hash of ['#/', '#/projects', '#/projects/trusscalc', '#/projects/trusscalc/plans', '#/decisions?case=empty',
    '#/projects/trusscalc/workflows/tasks/TASK-0001/runs/RUN-20261202T140733Z-a81c27', '#/projects/trusscalc/intent/tasks/TASK-0003']) {
    const route = parse(hash)
    expect(link(route)).toBe(hash === '#/' ? '#/' : hash)
  }
  expect(parse('#/inbox').screen).toBe('decisions')
  expect(parse('#/projects/trusscalc/tasks').screen).toBe('unknown')
  expect(parse('#/projects/trusscalc/workflows/tasks/TASK-0001')).toMatchObject({screen:'workflows', project:'trusscalc', task:'TASK-0001'})
})

it('IR-035 FR-174 a write carries the token of the page, the identifiers in the path and the typed field only', async () => {
  document.head.innerHTML = '<meta name="factory-token" content="tok-1234">'
  const calls = serve(() => fixture('action.normal.rejectDraft'))
  await post(operations.rejectDraft.path({project:'trusscalc', task:'TASK-0003'}), {reason:'too wide'})
  expect(calls[0].url).toBe('/v0/projects/trusscalc/intents/TASK-0003/reject')
  expect(calls[0].init?.method).toBe('POST')
  expect(header(calls[0],'X-Factory-Token')).toBe('tok-1234')
  expect(JSON.parse(calls[0].init?.body as string)).toEqual({reason:'too wide'})
  await post(operations.startRun.path({project:'trusscalc', task:'TASK-0003'}))
  expect(calls[1].init?.body).toBeUndefined()
  expect(isStarted({job:'JOB-20261224T100000Z-abcdef', resource:'/v0/jobs/JOB-20261224T100000Z-abcdef'})).toBe(true)
  expect(isStarted(fixture('action.normal.startRun'))).toBe(false)
})

it('IR-035 a job is looked at every two seconds until it is done', async () => {
  vi.useFakeTimers()
  let looks = 0
  const calls = serve(() => ({schema:'factory/command-center/0', resource:'job', outcome:'done', next:null, error:null, derived:{},
    data:{job:'JOB-1', operation:'submitIntent', state:++looks < 3 ? 'running' : 'done', started:'2026-12-24T10:00:00Z', ended:null,
      answer:looks < 3 ? null : fixture('action.normal.submitIntent')}}))
  const seen:string[] = []
  const stop = followJob('/v0/jobs/JOB-1', job => seen.push(job.state))
  await vi.advanceTimersByTimeAsync(0)
  expect(seen).toEqual(['running'])
  await vi.advanceTimersByTimeAsync(JOB_INTERVAL - 1)
  expect(calls.length).toBe(1)
  await vi.advanceTimersByTimeAsync(JOB_INTERVAL * 2)
  expect(seen).toEqual(['running','running','done'])
  expect(calls.map(call => call.url)).toEqual(['/v0/jobs/JOB-1','/v0/jobs/JOB-1','/v0/jobs/JOB-1'])
  stop()
})

it('IR-035 a job that failed, or a job the server does not know, ends the looking with what the server said', async () => {
  vi.useFakeTimers()
  const refused = {schema:'factory/command-center/0', resource:'job', outcome:'usage', data:{}, next:null, error:{code:'job_unknown', text:'no such job'}, derived:{}}
  serve(() => ({status:404, body:refused}))
  const seen:{state:string, answer:unknown}[] = []
  followJob('/v0/jobs/JOB-9', job => seen.push({state:job.state, answer:job.answer}))
  await vi.advanceTimersByTimeAsync(JOB_INTERVAL * 2)
  expect(seen).toEqual([{state:'failed', answer:refused}])
})

it('IR-026 refreshes on events and reconnect and closes the stream', () => {
  const close = vi.fn()
  const refresh = vi.fn()
  const stream = {onmessage:vi.fn(), onopen:vi.fn(), onerror:vi.fn(), close}
  vi.stubGlobal('EventSource', class { constructor() { return stream } })
  const stop = watch(refresh,vi.fn())
  stream.onmessage()
  stream.onerror()
  stream.onopen()
  stop()
  expect(refresh).toHaveBeenCalledTimes(2)
  expect(close).toHaveBeenCalledOnce()
})
