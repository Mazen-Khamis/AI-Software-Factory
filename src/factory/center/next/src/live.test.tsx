// What the page shows of the work that goes on, and what a refresh does to an open dialog (issue #149: W4, W5, W7, W8; #141).
import {act,useState} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {View} from './App'
import {Refresh} from './shared'
import {button,click,dialog,fixture,fixtureFor,flush,posts,render,serve,type} from './harness'

const RUN = 'RUN-20261202T140733Z-a81c27', HEAD = 'e8a9f90'
const live = {project:'live', session:'widened', workflow:'live', inbox:'live', draft:'live'}
let again:() => Promise<void>

// The page as the shell draws it: `again` is what an event of the stream does.
async function open(screen:string, project?:string, task?:string) {
  function Page() {
    const [revision,update] = useState(0)
    again = async () => { await act(async () => update(value => value + 1)); await flush() }
    return <Refresh.Provider value={() => update(value => value + 1)}><View route={{screen, project, task, query:''}} revision={revision}/></Refresh.Provider>
  }
  return render(<Page/>)
}

const rowOf = (container:Element, id:string) => [...container.querySelectorAll('tbody tr')].find(row => row.textContent!.includes(id))!
const why = (node:Element|null) => document.getElementById(node?.getAttribute('aria-describedby') ?? '')?.textContent
const runs = fixture('project.live').data.runs

beforeEach(() => { document.head.innerHTML = '<meta name="factory-token" content="tok">' })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = '' })

// ---------------------------------------------------------------- the dialog

it('#149 FR-174 an open dialog keeps the typed reason, its focus and its place while the page is read again', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('decision.rejected') : fixtureFor(url, {project:'warning', session:'widened'}))
  const page = await open('decisions')
  await click(button(page.container,'Reject the change'))
  const box = dialog()!
  await type(box.querySelector('textarea'),'the second case is not covered')
  button(box,'Cancel')!.focus()
  await again()
  await again()
  expect(dialog()).toBe(box)
  expect(box.querySelector('textarea')!.value).toBe('the second case is not covered')
  expect(document.activeElement).toBe(button(box,'Cancel'))
  expect(button(box,'Reject the change')!.disabled).toBe(false)
  await click(button(box,'Reject the change'))
  await flush()
  expect(JSON.parse(posts(calls)[0].init?.body as string)).toEqual({reason:'the second case is not covered'})
  page.unmount()
})

it('#149 FR-174 a head that changed under an open dialog is named, and nothing is sent before the new values were looked at', async () => {
  const project = fixture('project.warning')
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('decision.rejected') :
    url.endsWith('/projects/trusscalc') ? structuredClone(project) : fixtureFor(url, {session:'widened'}))
  const page = await open('decisions')
  await click(button(page.container,'Reject the change'))
  await type(dialog()!.querySelector('textarea'),'too wide')
  project.data.runs[1].head = 'c0ffee1'
  await again()
  const alert = dialog()!.querySelector('[role=alert]')!
  expect(alert.textContent).toContain('Head commit')
  expect(alert.textContent).toContain(HEAD)
  expect(dialog()!.querySelector('dl')!.textContent).toContain('c0ffee1')
  expect(button(dialog()!,'Reject the change')!.disabled).toBe(true)
  await click(button(dialog()!,'Reject the change'))
  expect(posts(calls)).toHaveLength(0)
  await click(button(dialog()!,'I have read the new values'))
  expect(dialog()!.querySelector('[role=alert]')).toBeNull()
  expect(dialog()!.querySelector('textarea')!.value).toBe('too wide')
  await click(button(dialog()!,'Reject the change'))
  await flush()
  expect(posts(calls)).toHaveLength(1)
  page.unmount()
})

it('#149 #150 FR-174 the draft that is approved is the one the dialog shows: a new head is sent only after a new look', async () => {
  const draft = fixture('draft.normal'), next = 'a'.repeat(40)
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.normal.approveDraft') :
    url.includes('/drafts/') ? structuredClone(draft) : fixtureFor(url, {session:'widened'}))
  const page = await open('drafts','trusscalc','TASK-0003')
  await click(button(page.container,'Approve the draft'))
  draft.data.head = next
  await again()
  expect(button(dialog()!,'Approve the draft')!.disabled).toBe(true)
  await click(button(dialog()!,'I have read the new values'))
  await click(button(dialog()!,'Approve the draft'))
  await flush()
  expect(posts(calls)[0].url).toContain(next)
  page.unmount()
})

it('#149 FR-174 a dialog whose session closed, or whose subject left the page, stays with its text and sends nothing', async () => {
  let inbox = fixture('inbox.normal'), session = fixture('session.widened')
  const calls = serve(url => url.endsWith('/inbox') ? inbox : url.endsWith('/session') ? session : fixtureFor(url))
  const page = await open('decisions')
  await click(button(page.container,'Reject the change'))
  await type(dialog()!.querySelector('textarea'),'my reason')
  session = fixture('session.empty')
  await again()
  expect(dialog()!.textContent).toContain('no session is open')
  expect(button(dialog()!,'Reject the change')!.disabled).toBe(true)
  inbox = fixture('inbox.empty')
  await again()
  expect(dialog()!.textContent).toContain('no longer')
  expect(dialog()!.querySelector('textarea')!.value).toBe('my reason')
  expect(button(dialog()!,'Reject the change')!.disabled).toBe(true)
  expect(posts(calls)).toHaveLength(0)
  page.unmount()
})

it('#149 FR-174 the answer of the core stays on the page when what was decided left it meanwhile', async () => {
  let inbox = fixture('inbox.normal')
  serve((url,init) => init?.method === 'POST' ? fixture('decision.normal') : url.endsWith('/inbox') ? inbox : fixtureFor(url, {project:'warning', session:'widened'}))
  const page = await open('decisions')
  await click(button(page.container,'Approve the change'))
  await click(button(dialog()!,'Approve the change'))
  await flush()
  inbox = fixture('inbox.empty')
  await again()
  expect(dialog()!.textContent).toContain('APR-20261206T093000Z-7c1d2e')
  expect(dialog()!.textContent).toContain(RUN)
  await click(button(dialog()!,'Close'))
  expect(dialog()).toBeNull()
  page.unmount()
})

it('#149 the answers typed to the questions of a draft survive a refresh', async () => {
  serve(url => fixtureFor(url, {draft:'questions', session:'widened'}))
  const page = await open('drafts','trusscalc','TASK-0004')
  await type(page.container.querySelector('textarea'),'A4, portrait')
  await again()
  expect(page.container.querySelector('textarea')!.value).toBe('A4, portrait')
  page.unmount()
})

it('#149 FR-164 a server that does not answer leaves what was read before, with the reason', async () => {
  let down = false
  serve(url => { if (down) throw Error('connection refused'); return fixtureFor(url,live) })
  const page = await open('project','trusscalc')
  down = true
  await again()
  expect(page.text()).toContain(runs[0].run)
  expect([...page.container.querySelectorAll('[role=alert]')].some(node => node.textContent!.includes('connection refused'))).toBe(true)
  down = false
  await again()
  expect(page.text()).not.toContain('connection refused')
  page.unmount()
})

// ---------------------------------------------------------------- the rows

it.each<string>(runs.map((run:{run:string}) => run.run))('#149 W4 W5 W7 FR-164 the row of %s says what is known, its next step and the job of its agent', async id => {
  serve(url => fixtureFor(url,live))
  const page = await open('project','trusscalc')
  const row = rowOf([...page.container.querySelectorAll('table')][1],id), run = runs.find((entry:{run:string}) => entry.run === id)
  const text = row.textContent!
  const words:Record<string,string> = {queued:'◇ Queued', running:'● Running', finished:'● Finished', failed:'■ Failed', unknown:'◇ Unknown'}
  for (const said of [run.task, 'Attempt ' + run.attempt, run.branch, '30 minutes · 40 turns', words[run.agent_job.state], run.next.text]) expect(text).toContain(said)
  expect(text).not.toContain('not available')
  if (run.agent_job.url) expect(row.querySelector('a[href="' + run.agent_job.url + '"]')).not.toBeNull()
  if (run.next.command) expect(text).toContain(run.next.command)
  if (run.plan) expect(text).toContain(run.plan)
  for (const reason of Object.values(run.not_yet)) expect(text).toContain(reason)
  if (run.github.pull_request) expect(text).toContain('#' + run.github.pull_request.number + ' ' + run.github.pull_request.state)
  if (run.github.stale) expect(text).toContain('▲ Not current')
  if (run.github.text) expect(text).toContain(run.github.text)
  page.unmount()
})

it('#149 W8 FR-174 what the server would refuse while a job runs is disabled and says which job, on every screen', async () => {
  serve(url => fixtureFor(url,live))
  const page = await open('project','trusscalc')
  const [tasks,table] = [...page.container.querySelectorAll('table')]
  const [,planned,clicked] = runs
  const resume = button(rowOf(table,clicked.run),'Resume the run')!
  expect(resume.disabled).toBe(true)
  expect(why(resume)).toContain(clicked.job.job)
  expect(why(button(rowOf(table,planned.run),'Resume the run'))).toContain(planned.job.plan)
  expect(why(button(rowOf(tasks,'TASK-0008'),'Start a run'))).toContain('Start a run')
  expect(button(rowOf(table,runs[0].run),'Resume the run')!.disabled).toBe(false)
  page.unmount()
  const decisions = await open('decisions')
  const item = [...decisions.container.querySelectorAll('article')].find(node => node.textContent!.includes(RUN))!
  expect(button(item,'Merge the change')!.disabled).toBe(true)
  expect(item.textContent).toContain('Verify the run')
  expect(button(item,'Reject the change')!.disabled).toBe(false)                  // the server does not refuse a decision for a job
  decisions.unmount()
})

it('#149 #151 a task that stopped says why beside its next step', async () => {
  serve(url => fixtureFor(url,live))
  const page = await open('project','trusscalc')
  const row = rowOf(page.container.querySelectorAll('table')[0],'TASK-0008')
  for (const said of ['the states are approved and no run is open', 'Stopped last', 'not_approved', 'Known on this machine only']) expect(row.textContent).toContain(said)
  page.unmount()
})

it('#149 W8 a draft whose job runs cannot be continued a second time', async () => {
  const draft = fixture('draft.drafting')
  draft.data.job = fixture('draft.live').data.job
  serve(url => url.includes('/drafts/') ? draft : fixtureFor(url,live))
  for (const screen of ['drafts','intent']) {
    const page = await open(screen,'trusscalc','TASK-0010')
    expect(why(button(page.container,'Continue the draft'))).toContain(draft.data.job.job)
    page.unmount()
  }
})

it('#149 W4 the workflow shows a running run in words, not only as data', async () => {
  serve(url => fixtureFor(url,live))
  const page = await open('workflows','trusscalc','TASK-0002')
  expect(page.text()).toContain('● Running')
  expect(page.text()).toContain('Attempt 2')
  expect(page.text()).toContain('the coding agent works on the run')
  page.unmount()
})

it('#149 FR-166 a public view shows no job, no next step and no command of a run', async () => {
  vi.resetModules()
  window.FACTORY_READ_ONLY = true
  window.FACTORY_DATA = {'projects/trusscalc':fixture('project.live'), 'projects/trusscalc/workflow':fixture('workflow.live'),
    overview:fixture('overview.normal'), portfolio:fixture('portfolio.normal')}
  try {
    const {View:Public} = await import('./App')
    for (const screen of ['project','workflows']) {
      const page = await render(<Public route={{screen, project:'trusscalc', task:'TASK-0002', query:''}} revision={0}/>)
      for (const hidden of ['JOB-', 'Next', 'the coding agent works', 'actions/runs/600']) expect(page.container.innerHTML).not.toContain(hidden)
      page.unmount()
    }
  } finally { delete window.FACTORY_READ_ONLY; delete window.FACTORY_DATA; vi.resetModules() }
})
