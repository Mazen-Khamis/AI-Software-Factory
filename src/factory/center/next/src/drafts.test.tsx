// F2 from the drafts resource (FR-190, RC-018): the list, one draft, the answers sent as one job, and a server without the route.
// The resource is built by another package of C.1e: its answers are test-only JSON under src/test-fixtures/.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {View} from './App'
import {JOB_INTERVAL} from './data'
import {answersText} from './drafts'
import {button,click,dialog,fixture,fixtureFor,flush,posts,render,serve,type} from './harness'
import list from './test-fixtures/drafts.normal.json'
import questions from './test-fixtures/draft.questions.json'
import ready from './test-fixtures/draft.ready.json'

const DRAFTS:Record<string,unknown> = {'projects/trusscalc/drafts':list, 'projects/trusscalc/drafts/TASK-0004':questions, 'projects/trusscalc/drafts/TASK-0003':ready}
const answer = (url:string) => DRAFTS[url.replace(/^\/v0\//,'').split('?')[0]] ?? fixtureFor(url, {session:'widened'})
const view = (project:string, task?:string) => render(<View route={{screen:'drafts', project, task, query:''}} revision={0}/>)

beforeEach(() => { document.head.innerHTML = '<meta name="factory-token" content="tok-of-this-start">'; vi.useFakeTimers() })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); document.body.innerHTML = '' })

it('FR-190 F2 the drafts of a project are listed, each with its state said and a link to it', async () => {
  serve(answer)
  const page = await view('trusscalc')
  for (const said of ['TASK-0003','▲ Questions to answer','▲ Ready for your review','● Approved','■ Rejected','draft/TASK-0004','2026-12-23 15:30',
    'Branch draft/TASK-0009 cannot be read: the branch holds no intent.md'])
    expect(page.text()).toContain(said)
  expect(page.container.querySelector('a[href="#/projects/trusscalc/drafts/tasks/TASK-0003"]')).not.toBeNull()
  page.unmount()
})

it('FR-164 F2 a project without a draft says what would appear', async () => {
  serve(url => url.endsWith('/drafts') ? {...list, data:{...list.data, drafts:[], unreadable:[]}} : answer(url))
  const page = await view('trusscalc')
  expect(page.text()).toContain('No draft in trusscalc')
  page.unmount()
})

it('FR-164 F2 a server without the drafts resource (404 route_unknown) shows "not available", not an error', async () => {
  serve(url => fixtureFor(url))
  const page = await view('trusscalc')
  expect(page.text()).toContain('Drafts of trusscalc: not available')
  expect(page.container.querySelector('[role=alert]')).toBeNull()
  page.unmount()
  const one = await view('trusscalc','TASK-0004')
  expect(one.text()).toContain('Draft TASK-0004: not available')
  one.unmount()
})

it('FR-190 F2 a draft shows the intent, each question with its assumption and its answer or a field for it, and no content yet', async () => {
  serve(answer)
  const page = await view('trusscalc','TASK-0004')
  expect(page.text()).toContain('Readers must be able to save a report as PDF.')
  expect(page.text()).toContain('Which page size should the PDF use?')
  expect(page.text()).toContain('Assumption if not answered: No drawings.')
  expect(page.text()).toContain('A4, portrait.')
  expect(page.container.querySelectorAll('textarea')).toHaveLength(2)
  expect(page.text()).toContain('The branch holds no draft yet.')
  expect(page.text().match(/none/g)).toHaveLength(4)
  expect(button(page.container,'Approve the draft')).toBeNull()
  expect(page.text()).toContain('waits for the answers')
  page.unmount()
})

it('FR-174 FR-190 F2 the answers go as one text to answerQuestions after the second click, and the job is followed to its end', async () => {
  let looks = 0
  const calls = serve((url,init) => {
    if (init?.method === 'POST') return {status:202, body:{job:'JOB-20261224T100000Z-abcdef', resource:'/v0/jobs/JOB-20261224T100000Z-abcdef'}}
    if (url.includes('/jobs/')) return {...fixture('job.running'), data:{...fixture('job.running').data, state:++looks < 2 ? 'running' : 'done',
      answer:looks < 2 ? null : fixture('action.normal.answerQuestions')}}
    return answer(url)
  })
  const page = await view('trusscalc','TASK-0004')
  const [second,third] = page.container.querySelectorAll('textarea')
  await type(second,'Yes, each drawing on its own page.')
  expect(button(page.container,'Answer the questions')).toBeNull()        // one open question is still without an answer
  await type(third,'The engineer who checks the truss.')
  await click(button(page.container,'Answer the questions'))
  const text = 'Question 2: Must the PDF hold the drawings of the truss?\nAnswer: Yes, each drawing on its own page.\n\n' +
    'Question 3: Who reads the report?\nAnswer: The engineer who checks the truss.'
  expect(dialog()!.querySelector('pre')!.textContent).toBe(text)
  expect(dialog()!.querySelector('textarea')).toBeNull()
  expect(posts(calls)).toHaveLength(0)
  await click(button(dialog()!,'Answer the questions'))
  await flush()
  expect(posts(calls)[0].url).toBe('/v0/projects/trusscalc/intents/TASK-0004/answers')
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({text})
  expect(dialog()!.textContent).toContain('running')
  await vi.advanceTimersByTimeAsync(JOB_INTERVAL)
  await flush()
  expect(dialog()!.textContent).toContain('done')
  page.unmount()
})

it('FR-190 F2 a draft ready for review shows its content and is rejected with a reason or approved in the session', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.rejectDraft') : answer(url))
  const page = await view('trusscalc','TASK-0003')
  expect(page.text()).toContain('requirements/REQ-0003.md')
  expect(page.text()).toContain('REQ-0003: The tool shall export the member forces as CSV')
  expect(page.text()).toContain('tests/acceptance/TASK-0003.md')
  expect(page.text()).toContain('each member is one line')
  expect(page.text()).toContain('Plannone')
  expect(button(page.container,'Approve the draft')!.disabled).toBe(false)
  await click(button(page.container,'Reject the draft'))
  await type(dialog()!.querySelector('textarea'),'the separator must be configurable')
  await click(button(dialog()!,'Reject the draft'))
  await flush()
  expect(posts(calls)[0].url).toBe('/v0/projects/trusscalc/intents/TASK-0003/reject')
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({reason:'the separator must be configurable'})
  page.unmount()
})

it('FR-190 the answers text is undefined until every open question has an answer', () => {
  const asked = [{number:1, text:'A?', assumption:null, answer:'yes'}, {number:2, text:'B?', assumption:'no', answer:null}]
  expect(answersText(asked,{})).toBeUndefined()
  expect(answersText(asked,{2:'  '})).toBeUndefined()
  expect(answersText(asked,{2:' no '})).toBe('Question 2: B?\nAnswer: no')
})

it('FR-164 F2 an unknown task (404 not_found) is an error with the text of the core', async () => {
  serve(url => url.endsWith('/drafts/TASK-0099') ? {status:404, body:{...questions, outcome:'usage', data:{}, error:{code:'not_found', text:'no draft branch draft/TASK-0099'}}} : answer(url))
  const page = await view('trusscalc','TASK-0099')
  expect(page.container.querySelector('[role=alert]')!.textContent).toContain('no draft branch draft/TASK-0099')
  page.unmount()
})
