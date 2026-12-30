// The four flows of C.1 (FR-190) against a fetch that answers the fixtures: what is sent, when, and what is shown.
import {useState} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {Act} from './Act'
import {CLASS_LABEL,operations,type Op} from './actions'
import {View} from './App'
import {JOB_INTERVAL} from './data'
import {Dialogs} from './Dialogs'
import {LIVE_INTERVAL,PLAN_STATES} from './Plans'
import {Refresh} from './shared'
import {button,click,dialog,fixture,fixtureFor,flush,failure,header,posts,render,serve,type,type Cases} from './harness'

const TOKEN = 'tok-of-this-start'
const sessions:Cases = {session:project => project === 'trusscalc' ? 'widened' : 'empty'}
const job = (state:string, answer:unknown) => ({schema:'factory/command-center/0', resource:'job', outcome:'done', next:null, error:null, derived:{},
  data:{job:'JOB-20261224T100000Z-abcdef', operation:'submitIntent', state, started:'2026-12-24T10:00:00Z', ended:state === 'running' ? null : '2026-12-24T10:01:00Z', answer}})
const view = (screen:string, project?:string, task?:string) => render(<View route={{screen, project, task, query:''}} revision={0}/>)

beforeEach(() => { document.head.innerHTML = `<meta name="factory-token" content="${TOKEN}">`; vi.useFakeTimers() })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); document.body.innerHTML = '' })

it('FR-190 F1 the overview shows each open session with its scope, and the terminal command where none is open', async () => {
  serve(url => fixtureFor(url,sessions))
  const page = await view('mission')
  const text = page.text()
  expect(text).toContain('SES-20261220T070000Z-7a8b9c')
  expect(text).toContain('2026-12-20 19:00')
  expect(text).toContain('change, plan-change, states, plan, decision, plan-control')
  expect(text).toContain('example/trusscalc')
  expect(text).toContain('25')
  expect(text).toContain('12')
  expect(text).toContain('No session')
  expect(text).toContain('factory serve --session')
  expect(button(page.container,'Close the session')).not.toBeNull()
  page.unmount()
})

it('FR-190 F1 F4 the inbox lists what waits, each with its control, disabled with the command where no session is open', async () => {
  serve(url => fixtureFor(url, {...sessions, inbox:'normal'}))
  const page = await view('decisions')
  const approve = button(page.container,'Approve the change')!
  expect(approve.disabled).toBe(false)
  expect(button(page.container,'Reject the change')!.disabled).toBe(false)
  expect(button(page.container,'Approve the states')!.disabled).toBe(false)
  const retry = button(page.container,'Retry')!
  expect(retry.disabled).toBe(true)
  expect(retry.parentElement!.textContent).toContain('factory decide BLK-20261203T082655Z-d4410f retry --note "<note>"')
  expect(retry.parentElement!.textContent).toContain('factory serve --session')
  expect(page.text()).toContain('turn_limit: the agent ended at its limit of 40 turns')
  expect(page.text()).toContain('EV-20261202T143958Z-b3a7c4')
  page.unmount()
})

it('FR-196 the dialog of every action shows its class and its effect before it can be confirmed', async () => {
  const calls = serve(() => fixture('action.normal.startRun'))
  for (const [op,operation] of Object.entries(operations)) {
    const page = await render(<Dialogs><Act op={op as Op} ids={{}} session={fixture('session.widened').data}/></Dialogs>)
    await click(button(page.container,operation.label))
    const shown = [...dialog()!.querySelectorAll('dl > *')].map(row => [...row.children].map(cell => cell.textContent))
    expect(shown.slice(0,2), op).toEqual([['Class', CLASS_LABEL[operation.class]], ['Effect', operation.effect]])
    page.unmount()
  }
  expect(posts(calls)).toHaveLength(0)
})

it('FR-174 nothing is sent before the second click; the dialog names what is signed and the command; the token goes with the identifier', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('decision.normal') : fixtureFor(url,sessions))
  const page = await view('decisions')
  await click(button(page.container,'Approve the change'))
  const box = dialog()!
  expect(box.getAttribute('aria-modal')).toBe('true')
  expect(box.contains(document.activeElement)).toBe(true)
  for (const named of ['TASK-0002','RUN-20261202T140733Z-a81c27','EV-20261202T143958Z-b3a7c4','SES-20261220T070000Z-7a8b9c','sha256:9c9294a5d4b5a5fb0f72c1c80083707547f16ddca0a317cde0f96260462a73cd',
    'factory approve change RUN-20261202T140733Z-a81c27', 'approves change'])
    expect(box.textContent).toContain(named)
  expect(posts(calls)).toHaveLength(0)
  await click(button(box,'Approve the change'))
  await flush()
  const sent = posts(calls)
  expect(sent).toHaveLength(1)
  expect(sent[0].url).toBe('/v0/changes/RUN-20261202T140733Z-a81c27/approve')
  expect(header(sent[0],'X-Factory-Token')).toBe(TOKEN)
  expect(sent[0].init?.body).toBeUndefined()
  expect(dialog()!.textContent).toContain('APR-20261206T093000Z-7c1d2e')
  expect(dialog()!.textContent).toContain('factory merge RUN-20261202T140733Z-a81c27')
  page.unmount()
})

it('FR-174 FR-173 a rejection needs its reason and sends the reason and nothing else; Escape closes the dialog', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('decision.rejected') : fixtureFor(url,sessions))
  const page = await view('decisions')
  await click(button(page.container,'Reject the change'))
  const box = dialog()!
  const confirm = button(box,'Reject the change')!
  expect(confirm.disabled).toBe(true)
  await type(box.querySelector('textarea'),'the test does not cover the second case')
  expect(confirm.disabled).toBe(false)
  await click(confirm)
  await flush()
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({reason:'the test does not cover the second case'})
  expect(header(posts(calls)[0],'Content-Type')).toBe('application/json')
  await click(button(dialog()!,'Close'))
  expect(dialog()).toBeNull()
  await click(button(page.container,'Reject the change'))
  await click(button(dialog()!,'Cancel'))
  expect(dialog()).toBeNull()
  expect(posts(calls)).toHaveLength(1)
  page.unmount()
})

it('SR-059 the approval of states names the commit they were read at, and waits while that commit is not known', async () => {
  const inbox = fixture('inbox.normal'), read = inbox.derived.commits[0].default
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.approveStates') : url.includes('/inbox') ? inbox : fixtureFor(url,sessions))
  const page = await view('decisions')
  await click(button(page.container,'Approve the states'))
  expect(dialog()!.textContent).toContain('Read at the commit' + read)
  await click(button(dialog()!,'Approve the states'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/projects/trusscalc/tasks/TASK-0003/heads/' + read + '/approve'])
  page.unmount()
  serve(url => url.includes('/inbox') ? {...inbox, derived:{...inbox.derived, commits:[]}} : fixtureFor(url,sessions))
  const unknown = await view('decisions')
  expect(button(unknown.container,'Approve the states')!.disabled).toBe(true)
  expect(unknown.text()).toContain('the commit of the default branch is not known yet')
  unknown.unmount()
})

it('FR-192 IR-035 a refusal of the core is shown in full, with its text and its next step', async () => {
  const refused = fixture('action.refused.approvePlan')
  serve((url,init) => init?.method === 'POST' ? {status:409, body:refused} : fixtureFor(url,sessions))
  const page = await view('decisions')
  await click(button(page.container,'Approve the states'))
  await click(button(dialog()!,'Approve the states'))
  await flush()
  const alert = dialog()!.querySelector('[role=alert]')!
  expect(alert.textContent).toContain('refused')
  expect(alert.textContent).toContain(refused.error.text)
  expect(alert.textContent).toContain(refused.error.code)
  expect(alert.textContent).toContain(refused.next.command)
  page.unmount()
})

it('FR-190 F2 an intent is a job, followed every two seconds to done; the page then shows the draft of the branch (issue #148)', async () => {
  let looks = 0
  const calls = serve((url,init) => {
    if (init?.method === 'POST') return {status:202, body:{job:'JOB-20261224T100000Z-abcdef', resource:'/v0/jobs/JOB-20261224T100000Z-abcdef'}}
    if (url.includes('/jobs/')) return job(++looks < 2 ? 'running' : 'done', looks < 2 ? null : fixture('action.normal.submitIntent'))
    if (url.includes('/drafts/')) return looks < 2 ? failure('not_found','this project has no draft of TASK-0003') : fixture('draft.questions')
    return fixtureFor(url,sessions)
  })
  function Page() {
    const [revision,update] = useState(0)
    return <Refresh.Provider value={() => update(revision + 1)}><View route={{screen:'intent', project:'trusscalc', query:''}} revision={revision}/></Refresh.Provider>
  }
  const page = await render(<Page/>)
  await type(page.container.querySelector('input'),'TASK-0003')
  expect(posts(calls)).toHaveLength(0)
  await click(button(page.container,'Submit intent'))
  await type(dialog()!.querySelector('textarea'),'Readers must be able to save a report as PDF.')
  await click(button(dialog()!,'Submit intent'))
  await flush()
  expect(posts(calls)[0].url).toBe('/v0/projects/trusscalc/intents/TASK-0003')
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({text:'Readers must be able to save a report as PDF.'})
  expect(dialog()!.textContent).toContain('running')
  expect(dialog()!.textContent).toContain('JOB-20261224T100000Z-abcdef')
  await vi.advanceTimersByTimeAsync(JOB_INTERVAL)
  await flush()
  expect(dialog()!.textContent).toContain('done')
  expect(dialog()!.textContent).toContain('answers')
  await click(button(dialog()!,'Close'))
  await flush()
  expect(page.text()).toContain('State▲ Questions to answer')
  expect(page.text()).toContain('Waits forowner')
  expect(button(page.container,'Reject the draft')).toBeNull()             // there is no draft to decide yet
  expect(button(page.container,'Approve the draft')).toBeNull()
  page.unmount()
})

it('FR-190 F2 a job that failed is shown as failed with the answer of the core', async () => {
  serve((url,init) => {
    if (init?.method === 'POST') return {status:202, body:{job:'JOB-20261224T100000Z-abcdef', resource:'/v0/jobs/JOB-20261224T100000Z-abcdef'}}
    if (url.includes('/jobs/')) return job('failed', fixture('action.refused.submitIntent'))
    return fixtureFor(url,sessions)
  })
  const page = await view('intent','trusscalc','TASK-0003')
  await click(button(page.container,'Submit intent'))
  await type(dialog()!.querySelector('textarea'),'Again')
  await click(button(dialog()!,'Submit intent'))
  await flush()
  expect(dialog()!.textContent).toContain('failed')
  expect(dialog()!.textContent).toContain('the branch draft/TASK-0003 exists')
  page.unmount()
})

it('FR-190 F3 a plan shows its budget used, its state from the records and beside it the process of this server, read again every few seconds; pause needs a reason and names the open session', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.pausePlan') : fixtureFor(url,sessions))
  const page = await view('plans','trusscalc')
  expect(page.text()).toContain('31 of 80 minutes · 0.17 of 0.42 USD')
  expect(page.text()).toContain('▲ Waits for the approval of a change · waits for the owner')
  expect(page.text()).toContain('A process of this server runs the plan now')
  const live = () => calls.filter(call => call.url.startsWith('/v0/plans/PLN-20261213T100000Z-1a2b3c/live')).length
  expect(live()).toBe(1)
  await vi.advanceTimersByTimeAsync(LIVE_INTERVAL)
  await flush()
  expect(live()).toBe(2)
  expect(button(page.container,'Start the plan')!.disabled).toBe(true)     // this server runs it already
  await click(button(page.container,'Pause the plan'))
  expect(dialog()!.textContent).toContain('80 minutes · 0.42 USD')
  expect(dialog()!.textContent).toContain('SES-20261220T070000Z-7a8b9c')
  await type(dialog()!.querySelector('textarea'),'budget review')
  await click(button(dialog()!,'Pause the plan'))
  await flush()
  expect(posts(calls)[0].url).toBe('/v0/projects/trusscalc/plans/PLN-20261213T100000Z-1a2b3c/pause')
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({reason:'budget review'})
  page.unmount()
})

it('FR-192 F3 without a session the controls of the owner\'s authority are disabled and the commands shown; starting and pausing a plan stay live', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.pausePlan') : fixtureFor(url, {session:'empty', 'plan-live':'elsewhere'}))
  const page = await view('plans','trusscalc')
  for (const label of ['Approve the plan','Resume the plan']) expect(button(page.container,label)!.disabled).toBe(true)
  expect(button(page.container,'Start the plan')!.disabled).toBe(false)
  await click(button(page.container,'Pause the plan'))
  expect(dialog()!.textContent).toContain('factory plan pause PLN-20261213T100000Z-1a2b3c --reason "<reason>"')
  expect(dialog()!.textContent).not.toContain('Valid until')
  expect(button(dialog()!,'Pause the plan')!.disabled).toBe(true)          // no reason yet
  await type(dialog()!.querySelector('textarea'),'budget review')
  await click(button(dialog()!,'Pause the plan'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/projects/trusscalc/plans/PLN-20261213T100000Z-1a2b3c/pause'])
  page.unmount()
  serve(url => fixtureFor(url, {session:'empty', plans:'states', 'plan-live':'empty'}))
  const states = await view('plans','trusscalc')
  expect([...states.container.querySelectorAll('button')].some(found => found.textContent === 'Resume the plan' && !found.disabled)).toBe(false)
  expect(states.text()).toContain('factory serve --session')               // the resumption of the paused plan keeps its rule
  states.unmount()
})

it('FR-190 F4 a blocker is decided with a note, the note and the identifiers sent and nothing else', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.decideBlocker') : fixtureFor(url, {session:'widened'}))
  const page = await view('decisions','beamcheck')
  await click(button(page.container,'Retry'))
  expect(dialog()!.textContent).toContain('BLK-20261203T082655Z-d4410f')
  expect(dialog()!.textContent).toContain('turn_limit')
  await type(dialog()!.querySelector('textarea'),'raise the turn limit')
  await click(button(dialog()!,'Retry'))
  await flush()
  expect(posts(calls)[0].url).toBe('/v0/projects/beamcheck/blockers/BLK-20261203T082655Z-d4410f/retry')
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({note:'raise the turn limit'})
  expect(dialog()!.textContent).toContain('DEC-20261220T093200Z-9e3f4a')
  page.unmount()
})

const card = (container:Element, code:string) => [...container.querySelectorAll('article')].find(node => node.textContent!.includes(
  fixture('plans.states').data.plans.find((plan:{state:{code:string}}) => plan.state.code === code).plan))!

it('#148 W13 W15 W17 FR-164 every state of a plan is said with shape, word, reason, next step and last activity', async () => {
  serve(url => fixtureFor(url, {session:'widened', plans:'states', 'plan-live':'empty'}))
  const page = await view('plans','trusscalc')
  for (const plan of fixture('plans.states').data.plans) {
    const shown = card(page.container,plan.state.code)
    const word = shown.querySelector('strong')!
    expect([word.textContent,word.className]).toEqual([PLAN_STATES[plan.state.code as keyof typeof PLAN_STATES].word, PLAN_STATES[plan.state.code as keyof typeof PLAN_STATES].tone])
    expect(shown.textContent).toContain(plan.state.text)
    if (plan.state.command) {
      const {command,powershell} = plan.state                            // one form, or one for each shell (#154)
      expect(shown.textContent).toContain('Next · ' + (powershell ? 'cmd' : 'cmd and PowerShell') + command)
      if (powershell) expect(shown.textContent).toContain('PowerShell' + powershell)
    }
    expect(shown.textContent!.includes('waits for the owner')).toBe(plan.state.waits_for_owner)
    expect(shown.textContent).toContain(plan.last_activity ? plan.last_activity.record : 'Last activity · none yet')
    for (const task of plan.tasks) if (task.waits_for) expect(shown.textContent).toContain('Waits for ' + task.waits_for)
  }
  expect(page.text().match(/● Finished/g)).toHaveLength(1)                 // a plan with tasks left never says it (W17)
  page.unmount()
})

it('#151 FR-182 a plan says why it stopped last, when, and what comes next; one without a stop says nothing', async () => {
  serve(url => fixtureFor(url, {plans:'states', 'plan-live':'empty'}))
  const page = await view('plans','trusscalc')
  const stop = fixture('plans.states').data.plans.find((plan:{last_stop?:unknown}) => plan.last_stop).last_stop
  const shown = card(page.container,'ready_to_continue').textContent
  for (const part of ['Stopped last', stop.code, stop.text, 'Next · ' + stop.next_step, stop.record]) expect(shown).toContain(part)
  expect(page.text().match(/Stopped last/g)).toHaveLength(1)
  page.unmount()
})

it('#151 FR-150 a task says why its single run stopped last, also while only this machine knows it', async () => {
  serve(url => fixtureFor(url))
  const page = await view('workflows','trusscalc')
  expect(page.text()).toContain('not_approved')
  expect(page.text()).toContain('Known on this machine only')
  page.unmount()
})

it.each([
  ['finished', [], 'The plan is finished.'], ['paused', ['Resume the plan'], 'The plan is paused: resume it first.'],
  ['not_approved', ['Approve the plan'], 'The plan is not approved.'], ['not_started', ['Start the plan','Pause the plan'], 'The plan is approved in its current states.'],
  ['ready_to_continue', ['Start the plan','Pause the plan'], 'The plan is not paused.'], ['blocked', ['Pause the plan'], 'Nothing of the plan can run now: see its state.'],
  ['waits', ['Pause the plan'], 'Nothing of the plan can run now: see its state.']
])('#148 FR-174 the state %s of a plan leaves the controls it has a use for: %j', async (code,live,reason) => {
  serve(url => fixtureFor(url, {session:'widened', plans:'states', 'plan-live':'empty'}))
  const page = await view('plans','trusscalc')
  const shown = card(page.container,code)
  const labels = ['Approve the plan','Start the plan','Pause the plan','Resume the plan']
  expect(labels.filter(label => !button(shown,label)!.disabled)).toEqual(live)
  expect(shown.textContent).toContain(reason)
  page.unmount()
})

it('#148 W3 FR-191 a plan this server did not start shows its state all the same; a process that ended is named beside it with its error', async () => {
  serve(url => fixtureFor(url, {...sessions, 'plan-live':'elsewhere'}))
  const page = await view('plans','trusscalc')
  expect(page.text()).toContain('▲ Waits for the approval of a change')
  expect(page.text()).toContain('This server runs no process for the plan.')
  expect(page.text()).not.toMatch(/not started by|not_started/)
  page.unmount()
  serve(url => fixtureFor(url, {...sessions, 'plan-live':'failed'}))
  const failed = await view('plans','trusscalc')
  expect(failed.text()).toContain('▲ Waits for the approval of a change')
  expect(failed.text()).toContain('The last process of this server for the plan is over')
  expect(failed.text()).toContain('■ github_unreachable')
  failed.unmount()
})

it('#148 W13 W15 FR-146 the inbox names a plan to approve and a plan to run, each with its control', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.startPlan') : fixtureFor(url, {...sessions, inbox:'plans'}))
  const page = await view('decisions','trusscalc')
  const [approve,run] = fixture('inbox.plans').data.items
  for (const said of ['▲ Plan to approve', '▲ Plan to run', approve.command, run.command, run.reason]) expect(page.text()).toContain(said)
  expect(button(page.container,'Approve the plan')!.disabled).toBe(false)
  await click(button(page.container,'Start the plan'))
  await click(button(dialog()!,'Start the plan'))
  await flush()
  expect(posts(calls).map(call => call.url)).toEqual(['/v0/projects/trusscalc/plans/' + run.plan + '/start'])
  page.unmount()
})
