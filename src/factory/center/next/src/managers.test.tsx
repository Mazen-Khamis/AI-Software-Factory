// The conversations with the managers (FR-197, FR-198), what they prepare (FR-199, SR-059, SR-060) and the meter below them (FR-204).
import {act} from 'react'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import type {Conversation} from '../generated/conversation'
import {View} from './App'
import {JOB_INTERVAL} from './data'
import {parse} from './route'
import {again,button,click,dialog,failure,fixture,fixtureFor,flush,posts,render,serve,type,type Cases} from './harness'

const JOB = '/v0/jobs/JOB-20261230T093000Z-abcdef'
const NOW = Date.parse('2026-12-30T09:30:00Z')
const running = {...fixture('job.normal'), data:{...fixture('job.normal').data, state:'running', started:'2026-12-30T09:29:00Z', ended:null, answer:null}}
const ended = (answer:unknown, state = 'done') => ({...running, data:{...running.data, state, answer}})
const data = (name:string) => fixture('conversation.' + name).data as Conversation

beforeEach(() => { vi.useFakeTimers({now:NOW}) })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); document.body.innerHTML = '' })

// The General Manager, or with a project its Operations Manager. `post` answers a question; `job` is what the job says now.
async function open(cases:Cases, {project, post = () => ({job:'JOB', resource:JOB}), job = () => running}:{project?:string, post?:(url:string) => unknown, job?:() => unknown} = {}) {
  const calls = serve((url,init) => init?.method === 'POST' ? post(url) : url === JOB ? job() : fixtureFor(url,cases))
  const page = await render(<View route={{screen:project ? 'project' : 'general-manager', project, query:''}}/>)
  return {...page, calls, box:page.container.querySelector('.conversation')!}
}
const field = (box:Element) => box.querySelector('textarea')!
const later = async (ms:number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms) }); await flush() }
const cards = (box:Element) => [...box.querySelectorAll('.prepared article')]
const cardOf = (box:Element, title:string) => box.querySelector('.prepared article[aria-label="' + title + '"]')!

// ------------------------------------------------------------------- FR-197, FR-198

it.each([['general-manager','normal',undefined,'/v0/manager/questions'], ['operations-manager','operations','trusscalc','/v0/projects/trusscalc/manager/questions']])
('FR-197 FR-198 %s: a suggested question is sent at one click, followed as a job, and its answer is said politely', async (_,conversation,project,url) => {
  let job:unknown = running
  const turn = {...data(conversation).turns[0], id:'ANS-20261230T093000Z-00000f', question:data(conversation).suggestions[0].text, answer:'Nothing waits.\nAll is done.'}
  const page = await open({conversation},{project, job:() => job})
  const asked = page.box.querySelector<HTMLButtonElement>('.suggestions button')!
  expect([...page.box.querySelectorAll('.suggestions button')].map(node => node.textContent)).toEqual(data(conversation).suggestions.map(one => one.text))
  await click(asked)
  expect(posts(page.calls).map(call => [call.url,call.init!.body])).toEqual([[url,JSON.stringify({question:asked.textContent})]])
  expect(document.activeElement).toBe(field(page.box))
  const log = page.box.querySelector('[role=log]')!
  expect(log.getAttribute('aria-live')).toBe('polite')
  expect(log.textContent).toContain('reads and answers · 0 s')
  expect(page.box.querySelector('progress')).toBeNull()
  expect(asked.disabled).toBe(true)
  await later(3000)
  expect(log.textContent).toContain('· 3 s')
  job = ended({...fixture('action.normal.askGeneralManager'), data:{turn}})
  await later(JOB_INTERVAL)
  expect(log.textContent).not.toContain('reads and answers')
  expect([...log.querySelectorAll('.words')].at(-1)!.textContent).toBe('Nothing waits.\nAll is done.')
  page.unmount()
})

it('FR-197 an answer that the conversation holds before the job has ended stands there once, and no question waits beside it', async () => {
  let turns = data('normal').turns
  const calls = serve((url,init) => init?.method === 'POST' ? {job:'JOB', resource:JOB} : url === JOB ? running :
    url === '/v0/manager' ? {...fixture('conversation.normal'), data:{...data('normal'), turns}} : fixtureFor(url))
  const page = await render(<View route={{screen:'general-manager', query:''}}/>), log = () => page.container.querySelector('.conversation [role=log]')!
  await click(page.container.querySelector('.suggestions button')!)
  expect(posts(calls)).toHaveLength(1)
  expect(log().textContent).toContain('reads and answers')
  turns = [...turns, {...turns[0], id:'ANS-20261230T093001Z-00000f', at:'2026-12-30T09:30:01Z', question:data('normal').suggestions[0].text, answer:'Nothing waits.'}]
  await again()
  expect(log().textContent).toContain('Nothing waits.')
  expect(log().textContent).not.toContain('reads and answers')
  page.unmount()
})

it('FR-197 Ctrl and Enter send a typed question; the field is empty once the server took it, and holds at most 2,000 characters', async () => {
  const page = await open({conversation:'empty'})
  expect(field(page.box).maxLength).toBe(2000)
  expect(button(page.box,'Ask')!.disabled).toBe(true)
  await type(field(page.box),'  Which tasks are open? ')
  await act(async () => { field(page.box).dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true})) })
  expect(posts(page.calls)).toHaveLength(0)
  await act(async () => { field(page.box).dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true})) })
  await flush()
  expect(posts(page.calls)[0].init!.body).toBe('{"question":"Which tasks are open?"}')
  expect(field(page.box).value).toBe('')
  page.unmount()
})

it('FR-197 an answer is text, with its lines and without any HTML, and its sources lead to screens of this page', async () => {
  const conversation = fixture('conversation.normal')
  conversation.data.turns[0].answer = 'First line\n<b>bold</b> **stars** `factory merge RUN-20261202T140733Z-a81c27`'
  conversation.data.turns[0].sources = [['run','RUN-20261202T140733Z-a81c27'],['plan','PLN-20261213T100000Z-1a2b3c'],['task','TASK-0002'],['requirement','REQ-0001'],['record','BLK-20261203T082655Z-d4410f'],
    ['record','EV-20261202T143958Z-b3a7c4']].map(([kind,ref]) => ({kind, ref, project:'trusscalc'}))
  serve(url => url.endsWith('/manager') ? conversation : fixtureFor(url))
  const page = await render(<View route={{screen:'general-manager', query:''}}/>)
  const turn = page.container.querySelector('.log article')!
  expect(turn.querySelector('.words')!.textContent).toBe(conversation.data.turns[0].answer)
  expect(turn.querySelector('.words')!.childElementCount).toBe(0)
  expect(turn.querySelectorAll('button')).toHaveLength(0)
  const at = [...turn.querySelectorAll('.sources a')].map(node => parse(node.getAttribute('href')!))
  expect(at.map(({screen,run,plan,task}) => [screen, run ?? plan ?? task])).toEqual([['project','RUN-20261202T140733Z-a81c27'],['plans','PLN-20261213T100000Z-1a2b3c'],['engineering','TASK-0002'],
    ['network',undefined],['decisions',undefined],['evidence',undefined]])
  expect(at.every(route => route.project === 'trusscalc')).toBe(true)
  page.unmount()
})

it('FR-197 while an earlier question is answered a new one is not lost: it stands in the field, and the earlier one is followed', async () => {
  const busy = {...failure('job_running','the job works on this already',{action:'ask ' + JOB}), outcome:'refused'}
  const page = await open({conversation:'empty'},{post:() => ({status:409, body:busy})})
  await type(field(page.box),'And now?')
  await click(button(page.box,'Ask'))
  await flush()
  expect(field(page.box).value).toBe('And now?')
  expect(page.box.textContent).toContain('Yours was not sent')
  expect(page.calls.map(call => call.url)).toContain(JOB)
  expect(page.box.textContent).toContain('1 min 0 s')
  page.unmount()
})

it.each([['refused','manager_not_configured'], ['error','core_not_answered']])('FR-161 FR-197 a question the core did not answer (%s) shows the reason and can be asked again', async (name,code) => {
  const page = await open({conversation:'empty'},{job:() => ended(fixture('action.' + name + '.askGeneralManager'), name === 'error' ? 'failed' : 'done')})
  await click(button(page.box,'What waits for me?'))
  await flush()
  expect(page.box.querySelector('.log [role=alert]')!.textContent).toContain(code)
  await click(button(page.box,'Ask again'))
  expect(posts(page.calls).map(call => call.init!.body)).toEqual(Array(2).fill('{"question":"What waits for me?"}'))
  page.unmount()
})

it('FR-161 without an answer of the server the question stays, and the page says that it was not sent', async () => {
  const page = await open({conversation:'empty'},{post:() => { throw Error('down') }})
  await type(field(page.box),'Are you there?')
  await click(button(page.box,'Ask'))
  await flush()
  expect(page.box.textContent).toContain('the local server does not answer; the question was not sent')
  expect(field(page.box).value).toBe('Are you there?')
  page.unmount()
})

it('FR-161 FR-197 a failed answer the core kept is said once, with its reason, and can be asked again', async () => {
  const {question,error} = data('failed').turns[0]
  const page = await open({conversation:'failed'},{job:() => ended({...failure(error!.code,error!.text), outcome:'refused'})})
  expect(page.box.textContent).toContain('✕ Unavailable · no answer ' + error!.text)
  await click(button(page.box,'Ask again'))
  await flush()
  expect(posts(page.calls)[0].init!.body).toBe(JSON.stringify({question}))
  expect(page.box.textContent!.split(error!.text)).toHaveLength(2)
  page.unmount()
})

it('FR-161 SR-060 a manager without a key says which variable is missing; its suggested questions are visible and send nothing', async () => {
  const page = await open({conversation:'unconfigured'})
  expect(page.box.textContent).toContain('◈ Restricted · needs FACTORY_ASSISTANT_API_KEY')
  expect(page.box.textContent).toContain('start the server again: ')
  const controls = [...page.box.querySelectorAll<HTMLButtonElement|HTMLTextAreaElement>('.suggestions button, textarea')]
  expect(controls).toHaveLength(5)
  for (const control of controls) expect([control.disabled,document.getElementById(control.getAttribute('aria-describedby')!)!.textContent!.includes('FACTORY_ASSISTANT_API_KEY')]).toEqual([true,true])
  page.unmount()
})

it('SR-060 a project that is not open is refused with the reason of the core, and nothing can be asked', async () => {
  const page = await open({conversation:'restricted'},{project:'beamcheck'})
  expect(page.box.textContent).toContain('✕ Unavailable · ' + data('restricted').refused)
  expect(page.box.textContent).not.toContain('FACTORY_ASSISTANT_API_KEY')
  expect([...page.box.querySelectorAll<HTMLButtonElement>('.suggestions button')].every(node => node.disabled)).toBe(true)
  page.unmount()
})

it('FR-197 a new conversation asks once before it deletes the old one; an empty one offers none', async () => {
  const page = await open({conversation:'normal'},{post:() => fixture('action.normal.newGeneralConversation')})
  await click(button(page.box,'New conversation'))
  expect(dialog()!.textContent).toContain('Deletes the conversation with the General Manager on this machine')
  expect(dialog()!.textContent).toContain('Nobody: nothing is signed')
  expect(dialog()!.textContent).not.toContain('recording key')
  expect(posts(page.calls)).toHaveLength(0)
  await click(button(dialog()!,'New conversation'))
  expect(posts(page.calls).map(call => call.url)).toEqual(['/v0/manager/conversations'])
  page.unmount()
  document.body.innerHTML = ''
  const empty = await open({conversation:'empty'})
  expect(empty.box.textContent).toContain('○ No data · nothing was asked yet')
  expect(button(empty.box,'New conversation')).toBeNull()
  empty.unmount()
})

// ------------------------------------------------------------------- FR-204

it('FR-204 the meter shows the use of the conversation and of the day as the core sums it, and a cost it does not know as not known', async () => {
  const conversation = fixture('conversation.normal'), {meter} = conversation.data as Conversation
  Object.assign(meter.conversation,{estimated_cost_usd:null, without_estimate:2})
  Object.assign(meter.day,{estimated_cost_usd:1.5, without_estimate:1})
  serve(url => url.endsWith('/manager') ? conversation : fixtureFor(url))
  const page = await render(<View route={{screen:'general-manager', query:''}}/>)
  const rows = [...page.container.querySelectorAll('.meter tbody tr')].map(row => [...row.children].map(cell => cell.textContent))
  expect(rows).toEqual([['This conversation','2','13,300','550','not known▲ 2 without an estimate'], ['Today, in UTC','3','18,300','750','1.50▲ 1 without an estimate']])
  expect(page.container.querySelector('.log article small')!.textContent).toBe('claude-haiku-5-5 · 6,200 tokens in · 240 out · < 0.01 USD, estimated')
  page.unmount()
})

// ------------------------------------------------------------------- FR-199, SR-059

it('FR-199 a prepared action shows its class, project, subject, inputs, expiry and its reason as the words of a model, and that nothing was done', async () => {
  const page = await open({conversation:'prepared'}), prepared = data('prepared').prepared
  expect(cards(page.box)).toHaveLength(prepared.length)
  expect(page.box.querySelector('.prepared')!.textContent).toContain('Nothing of this was done')
  prepared.forEach(one => {
    const text = cardOf(page.box,one.title).textContent!
    for (const said of [one.subject,...Object.values(one.inputs),one.reason,one.expires.slice(0,10),'Why, in the words of a model',one.project ?? 'the workspace',one.why ?? '']) expect(text, one.id).toContain(said)
    expect([...cardOf(page.box,one.title).querySelectorAll('button,a.button')].length > 0, one.id).toBe(one.state === 'open')
  })
  for (const word of ['▲ Open','◇ Expired','◇ Out of date','◇ Dismissed']) expect(page.box.textContent).toContain(word)
  page.unmount()
})

it('FR-199 SR-059 "Open" opens the ordinary dialog with the prepared values, which sends the ordinary request and no prepared identifier', async () => {
  const page = await open({conversation:'operations'},{project:'trusscalc'}), [one] = data('operations').prepared
  await click(button(page.box,'Open: Submit intent'))
  for (const said of ['trusscalc','TASK-0012',one.inputs.text,one.reason,'Why, in the words of a model','the Operations Manager, a model']) expect(dialog()!.textContent).toContain(said)
  expect(dialog()!.querySelector('textarea')).toBeNull()
  expect(posts(page.calls)).toHaveLength(0)
  await click(button(dialog()!,'Submit intent'))
  expect(posts(page.calls).map(call => [call.url,call.init!.body])).toEqual([['/v0/projects/trusscalc/intents/TASK-0012',JSON.stringify({text:one.inputs.text})]])
  page.unmount()
})

it('FR-192 FR-199 a prepared pause needs an open session as every pause does, and then sends its reason', async () => {
  const closed = await open({conversation:'normal', session:'empty'})
  expect(cardOf(closed.box,'Pause the plan').textContent).toContain('◈ Restricted · needs an open session')
  expect(button(closed.box,'Open: Pause the plan')!.disabled).toBe(true)
  closed.unmount()
  document.body.innerHTML = ''
  const page = await open({conversation:'normal', session:'widened'},{post:() => fixture('action.normal.pausePlan')})
  await click(button(page.box,'Open: Pause the plan'))
  await click(button(dialog()!,'Pause the plan'))
  expect(posts(page.calls).map(call => [call.url,call.init!.body])).toEqual([['/v0/projects/trusscalc/plans/PLN-20261213T100000Z-1a2b3c/pause','{"reason":"The budget is discussed first."}']])
  page.unmount()
})

it('FR-199 the dialog of a prepared action that is over meanwhile confirms nothing, and the page reads again when one expires', async () => {
  let name = 'operations'
  const calls = serve(url => fixtureFor(url,{conversation:name}))
  const page = await render(<View route={{screen:'project', project:'trusscalc', query:''}}/>)
  await click(button(page.container,'Open: Submit intent'))
  name = 'first'
  const before = calls.length
  await later(24 * 3600 * 1000)
  expect(calls.length).toBeGreaterThan(before)
  expect(button(dialog()!,'Submit intent')!.disabled).toBe(true)
  expect(dialog()!.textContent).toContain('Not possible now')
  page.unmount()
})

it('FR-199 ADR-0027 an approval is never opened from a conversation, whatever an answer holds', async () => {
  const conversation = fixture('conversation.operations')
  Object.assign(conversation.data.prepared[0],{action:'approvePlan', title:'Approve the plan'})
  serve(url => url.endsWith('/manager') ? conversation : fixtureFor(url,{session:'widened'}))
  const page = await render(<View route={{screen:'project', project:'trusscalc', query:''}}/>)
  expect(button(cardOf(page.container,'Approve the plan'),'Open: Approve the plan')!.disabled).toBe(true)
  await again()
  expect(cardOf(page.container,'Approve the plan').textContent).toContain('this page opens no such action from a conversation')
  page.unmount()
})

it('FR-199 a prepared project opens the form of a new project, and "Dismiss" names the prepared action after a second click', async () => {
  const page = await open({conversation:'normal'},{post:() => fixture('action.normal.dismissGeneralAction')}), [one] = data('normal').prepared
  const card = cardOf(page.box,'Create a project')
  expect(parse(card.querySelector('a.button')!.getAttribute('href')!)).toMatchObject({screen:'new-project', inputs:{...one.inputs, prepared:one.id}})
  await click(button(card,'Dismiss'))
  expect(posts(page.calls)).toHaveLength(0)
  await click(button(dialog()!,'Dismiss the prepared action'))
  expect(posts(page.calls).map(call => call.url)).toEqual(['/v0/manager/prepared/' + one.id + '/dismiss'])
  page.unmount()
})
