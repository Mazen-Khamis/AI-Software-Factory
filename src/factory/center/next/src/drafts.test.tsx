// F2 from the drafts resource (FR-190, RC-018): the list, one draft, the answers sent as one job, and a server without the route.
// The resource is built by another package of C.1e: its answers are test-only JSON under src/test-fixtures/.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {View} from './App'
import {JOB_INTERVAL} from './data'
import {answersText} from './drafts'
import {button,click,dialog,failure,fixture,fixtureFor,flush,posts,render,serve,type} from './harness'
import list from './test-fixtures/drafts.normal.json'
import questions from './test-fixtures/draft.questions.json'
import ready from './test-fixtures/draft.ready.json'

const DRAFTS:Record<string,unknown> = {'projects/trusscalc/drafts':list, 'projects/trusscalc/drafts/TASK-0004':questions, 'projects/trusscalc/drafts/TASK-0003':ready}
const answer = (url:string) => DRAFTS[url.replace(/^\/v0\//,'').split('?')[0]] ?? fixtureFor(url, {session:'widened'})
const view = (project:string, task?:string) => render(<View route={{screen:'drafts', project, task, query:''}}/>)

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

it('FR-164 F2 a server without the drafts resource (404 route_unknown) shows "Unavailable" with the reason, not an error', async () => {
  serve(url => url.includes('/drafts') ? failure('route_unknown','no resource at ' + url) : fixtureFor(url))
  const page = await view('trusscalc')
  expect(page.text()).toContain('Drafts of trusscalc ✕ Unavailable · this server has no such resource yet')
  expect(page.container.querySelector('[role=alert]')).toBeNull()
  page.unmount()
  const one = await view('trusscalc','TASK-0004')
  expect(one.text()).toContain('Draft TASK-0004 ✕ Unavailable · this server has no such resource yet')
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
  await click(button(page.container,'Approve the draft'))                  // bound to the head the page showed (issue #150)
  expect(dialog()!.textContent).toContain('factory approve task TASK-0003 --from draft/TASK-0003 --draft-head ' + ready.data.head)
  await click(button(dialog()!,'Approve the draft'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/projects/trusscalc/drafts/TASK-0003/heads/' + ready.data.head + '/approve'])
  await click(button(dialog()!,'Close'))
  calls.length = 0
  await click(button(page.container,'Reject the draft'))
  await type(dialog()!.querySelector('textarea'),'the separator must be configurable')
  await click(button(dialog()!,'Reject the draft'))
  await flush()
  expect(posts(calls)[0].url).toBe('/v0/projects/trusscalc/intents/TASK-0003/reject')
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({reason:'the separator must be configurable'})
  page.unmount()
})

it('FR-190 F2 a draft whose job wrote nothing is continued from the browser, without a body; a draft that waits for the human is not (issue #139)', async () => {
  const nothing = {...questions, data:{...questions.data, state:'drafting', waits_for:'drafter', phase_due:'questions', questions:[], answers:null, content:null}}
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.refused.continueDraft') : url.endsWith('/drafts/TASK-0004') ? nothing : answer(url))
  const page = await view('trusscalc','TASK-0004')
  await click(button(page.container,'Continue the draft'))
  expect(dialog()!.textContent).toContain('factory intent TASK-0004')
  await click(button(dialog()!,'Continue the draft'))
  await flush()
  expect(posts(calls).map(call => [call.url,call.init?.body])).toEqual([['/v0/projects/trusscalc/intents/TASK-0004/continue',undefined]])
  expect(dialog()!.textContent).toContain('ended with \'failure\' and no package')
  page.unmount()
  const waits = await view('trusscalc','TASK-0004')
  expect(button(waits.container,'Continue the draft')).not.toBeNull()
  waits.unmount()
  serve(answer)
  for (const task of ['TASK-0003','TASK-0004']) {
    const asked = await view('trusscalc',task)
    expect(button(asked.container,'Continue the draft')).toBeNull()
    asked.unmount()
  }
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

const PLAN = 'PLN-20261224T081500Z-4c5d6e'
const planDraft = (url:string) => url.endsWith('/drafts/TASK-0008') ? fixture('draft.plan') : answer(url)

it('#150 W12 FR-181 a draft that is a plan says so, with its goal, tasks, budget, attempts and team, and is approved as a plan', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? {status:202, body:{job:'JOB-20261224T100000Z-abcdef', resource:'/v0/jobs/JOB-20261224T100000Z-abcdef'}} :
    url.includes('/jobs/') ? {...fixture('job.running'), data:{...fixture('job.running').data, state:'done', answer:fixture('action.normal.approvePlanDraft')}} : planDraft(url))
  const page = await view('trusscalc','TASK-0008')
  for (const said of ['This draft is the plan ' + PLAN, 'The member forces are listed, then printed as a table.', 'Print the list as a table.',
    'src/trusscalc/report/', '48 minutes · 0.62 USD', 'Attempts per task2', 'Implementer'])
    expect(page.text()).toContain(said)
  expect(button(page.container,'Approve the draft')).toBeNull()            // never offered as one task
  await click(button(page.container,'Approve the plan'))
  for (const named of ['TASK-0008, TASK-0010', '48 minutes · 0.62 USD', 'draft/TASK-0008', '7a9e1d2', 'SES-20261220T070000Z-7a8b9c', 'Policy clause',
    'Plans the policy coversPLN-20261213T100000Z-1a2b3c', 'factory approve plan ' + PLAN + ' --from draft/TASK-0008 --draft-head 7a9e1d2c4b6a79881726354a5b6c7d8e9f0a1b2c'])
    expect(dialog()!.textContent).toContain(named)
  expect(posts(calls)).toHaveLength(0)
  await click(button(dialog()!,'Approve the plan'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/projects/trusscalc/drafts/TASK-0008/heads/7a9e1d2c4b6a79881726354a5b6c7d8e9f0a1b2c/plans/' + PLAN + '/approve'])
  expect(posts(calls)[0].init?.body).toBeUndefined()
  expect(dialog()!.textContent).toContain('done')
  page.unmount()
})

it('#150 W12 SR-056 a plan outside the policy: the refusal of the core is shown with its text', async () => {
  const refused = fixture('action.refused.approvePlanDraft')
  serve((url,init) => init?.method === 'POST' ? {status:409, body:refused} : planDraft(url))
  const page = await view('trusscalc','TASK-0008')
  await click(button(page.container,'Approve the plan'))
  await click(button(dialog()!,'Approve the plan'))
  await flush()
  expect(dialog()!.querySelector('[role=alert]')!.textContent).toContain('the policy does not list the plan ' + PLAN + ' in plans')
  page.unmount()
})

it.each([[null,'the plan has no cost estimate'],[25.5,'the plan costs more than a session may approve, 25.00 USD per plan']])
('SR-056 FR-181 a plan of %s USD that no session can approve says so before a click, with the command for the terminal', async (cost,why) => {
  const plan = fixture('draft.plan')
  plan.data.plan.budget.cost_usd = cost
  serve(url => url.endsWith('/drafts/TASK-0008') ? plan : answer(url))
  const page = await view('trusscalc','TASK-0008')
  expect(button(page.container,'Approve the plan')).toBeNull()
  expect(page.text()).toContain('A session cannot approve this plan: ' + why)
  expect(page.text()).toContain('factory approve plan ' + PLAN + ' --from draft/TASK-0008 --draft-head ')
  expect(button(page.container,'Reject the draft')).not.toBeNull()
  page.unmount()
})

it('#150 W12 FR-192 without a session the plan of a draft is shown and its approval is disabled with the command', async () => {
  serve(url => url.endsWith('/session') ? fixture('session.empty') : planDraft(url))
  const page = await view('trusscalc','TASK-0008')
  const approve = button(page.container,'Approve the plan')!
  expect(approve.disabled).toBe(true)
  expect(approve.parentElement!.textContent).toContain('factory approve plan ' + PLAN + ' --from draft/TASK-0008')
  page.unmount()
})

it('#150 W12 the screen of the intent never offers a plan as one task: it leads to the draft with the plan', async () => {
  serve(planDraft)
  const page = await render(<View route={{screen:'intent', project:'trusscalc', task:'TASK-0008', query:''}}/>)
  expect(button(page.container,'Reject the draft')).not.toBeNull()
  expect(button(page.container,'Approve the draft')).toBeNull()
  expect(page.container.querySelector('a[href="#/projects/trusscalc/drafts/tasks/TASK-0008"]')!.textContent).toContain('This draft is a plan')
  page.unmount()
})

it.each([['drafting','TASK-0010','● With the drafter · its questions are due','The drafter reads the intent'],
  ['answered','TASK-0005','● With the drafter · the draft is due','The answers are given'], ['questions','TASK-0004','▲ Questions to answer','waits for the answers'],
  ['approved','TASK-0007','● Approved and merged (PR #41)','the task is on the default branch'], ['planned','TASK-0011','● Approved and merged (PR #37)','the plan is on the default branch']])
('#148 W1 W2 FR-164 the draft %s says whom it waits for, or where it went', async (name,task,word,next) => {
  serve(url => url.endsWith('/drafts/' + task) ? fixture('draft.' + name) : answer(url))
  const page = await view('trusscalc',task)
  expect(page.text()).toContain('State' + word)
  expect(page.text()).toContain(next)
  if (name !== 'questions') expect(page.text()).not.toContain('Questions to answer')
  if (name === 'approved') expect(page.container.querySelector('a[href="#/projects/trusscalc/tasks/TASK-0007"]')!.textContent).toContain('Task TASK-0007')
  if (name === 'planned') expect(page.container.querySelector('a[href="#/projects/trusscalc/plans"]')!.textContent).toContain('Plan PLN-20261213T100000Z-1a2b3c')
  page.unmount()
})

it('#148 W2 an approved draft whose merge commit names no pull request is merged without a number, and the list links to where it went', async () => {
  const listed = fixture('drafts.normal')
  listed.data.drafts.find((draft:{task:string}) => draft.task === 'TASK-0007').merged.pull_request = null
  serve(url => url.endsWith('/drafts') ? listed : answer(url))
  const page = await view('trusscalc')
  for (const said of ['● Approved and mergedTask TASK-0007 →', '● Approved and merged (PR #37)Plan PLN-20261213T100000Z-1a2b3c →', '● With the drafter'])
    expect(page.text()).toContain(said)
  page.unmount()
})
