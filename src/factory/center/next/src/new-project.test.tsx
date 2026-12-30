// Creating a project from the page (FR-200, SR-058): the form, what the dialog says before the second click, and what the core answers.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import type {Conversation} from '../generated/conversation'
import {CREATE_STEPS} from './actions'
import {App,View} from './App'
import type {Inputs} from './route'
import {again,button,click,dialog,failure,fixture,fixtureFor,posts,render,serve,type,type Cases} from './harness'

const inputs = {name:'plates', confidentiality:'open', description:'Checks steel plates.'}
const create = (container:Element) => button(container,'Create a project')!
async function open(given:Inputs = inputs, answer:unknown = fixture('action.refused.project-create'), cases:Cases = {}) {
  const calls = serve((url,init) => init?.method === 'POST' ? answer : fixtureFor(url,cases))
  return {...await render(<View route={{screen:'new-project', inputs:given, query:''}}/>), calls}
}
async function confirmed(answer:unknown, given:Inputs = inputs) {
  const page = await open(given,answer)
  await click(create(page.container))
  await click(create(dialog()!))
  return page
}

beforeEach(() => { vi.stubGlobal('EventSource', class { close() {} }) })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = ''; location.hash = '' })

it('FR-174 FR-196 FR-200 a new project is sent after the second click only, with its class, and the refusal shows the command to type', async () => {
  const calls = serve((url,init) => init?.method === 'POST' ? fixture('action.refused.project-create') : fixtureFor(url))
  const page = await render(<View route={{screen:'new-project', query:''}}/>)
  expect(button(page.container,'Create a project')!.disabled).toBe(true)
  await type(page.container.querySelector('input'),'plates')
  await type(page.container.querySelector('textarea'),'Checks steel plates.')
  await click(button(page.container,'Create a project'))
  for (const said of ['Approval required','plates','open','Checks steel plates.','factory project create plates --confidentiality open']) expect(dialog()!.textContent).toContain(said)
  expect(posts(calls)).toEqual([])
  await click(button(dialog()!,'Create a project'))
  expect(posts(calls).map(call => [call.url,call.init!.body])).toEqual([['/v0/new-projects/plates/open','{"description":"Checks steel plates."}']])
  expect(dialog()!.textContent).toContain('Nothing was created yet')
  expect(dialog()!.querySelector('.command code')!.textContent).toContain('factory project create plates')
  page.unmount()
})

it.each(['project_not_open','not_in_configuration','no_session','frame_needs_human_key'])('FR-200 SR-058 %s is the normal way and no error: the command in both forms, its five steps, and what comes after', async code => {
  const answer = fixture('action.refused.project-create')
  answer.error.code = code
  answer.next = {command:'factory project create plates --description="a"', powershell:"factory project create plates --description='a'"}
  const page = await confirmed(answer)
  for (const place of ['dialog','page']) {                     // it stays on the page once the dialog is closed
    if (place === 'page') await click(button(dialog()!,'Close'))
    const box = dialog() ?? page.container.querySelectorAll('section')[1]
    expect(box.textContent).toContain('Run this in your terminal')
    expect([...box.querySelectorAll('.command code')].map(node => node.textContent)).toEqual([answer.next.command,answer.next.powershell])
    expect([...box.querySelectorAll('.command button')].map(node => node.textContent)).toEqual(['Copy','Copy'])
    expect([...box.querySelectorAll('ol li')].map(node => node.textContent)).toEqual(Object.values(CREATE_STEPS))
    expect(box.textContent).toContain('the project is in the workspace')
    expect(box.textContent).toContain('sign its policy, before the first intent and before factory serve --session')
    expect(box.querySelector('[role=alert],.refused'), place).toBeNull()
  }
  page.unmount()
})

it('FR-200 the command on the page goes away when a value is changed, because it names the values of before', async () => {
  const page = await confirmed(fixture('action.refused.project-create'))
  await click(button(dialog()!,'Close'))
  expect(page.container.querySelector('.command')).not.toBeNull()
  await type(page.container.querySelector('input'),'beams')
  expect(page.container.querySelector('.command')).toBeNull()
  page.unmount()
})

it('FR-200 a step that failed is named, with what exists and the command that goes on', async () => {
  const answer = fixture('action.failed.project-create'), page = await confirmed(answer), alert = dialog()!.querySelector('[role=alert]')!
  expect(alert.textContent).toContain(answer.error.text)
  expect([...alert.querySelectorAll('li')].filter(node => node.textContent!.includes('did not finish')).map(node => node.textContent)).toEqual([CREATE_STEPS.push + ' ■ did not finish'])
  expect(alert.querySelector('.command code')!.textContent).toBe(answer.next.command)
  page.unmount()
})

it('FR-200 a project that was created shows its steps, what exists and what waits, as the core says', async () => {
  const answer = fixture('action.normal.project-create'), page = await confirmed(answer)
  for (const said of [...answer.data.steps.map((one:{title:string}) => one.title), ...answer.data.exists, answer.data.waiting[0].why]) expect(dialog()!.textContent).toContain(said)
  expect(dialog()!.querySelector('a')!.getAttribute('href')).toBe('#/projects/plates')
  page.unmount()
})

it('FR-161 FR-200 any other refusal is shown as every answer is, with its code', async () => {
  const page = await confirmed(fixture('action.error.project-create'))
  expect(dialog()!.querySelector('.answer.refused')!.textContent).toContain('core_not_answered')
  expect(dialog()!.textContent).not.toContain('Run this in your terminal')
  page.unmount()
})

it.each([['Plates',false], ['-plates',false], ['con',false], ['a b',false], ['plates-2',true], ['console',true]])('FR-200 the name %s follows the rule of the catalog: %s', async (name,fits) => {
  const page = await open({...inputs, name})
  expect(create(page.container).disabled).toBe(!fits)
  expect(page.container.querySelector('input')!.getAttribute('aria-invalid')).toBe(String(!fits))
  page.unmount()
})

it('FR-200 SR-040 each level says what it means; local is Restricted with its reason and cannot be sent', async () => {
  const page = await open({...inputs, confidentiality:'local'}), level = (of:string) => page.container.querySelector<HTMLInputElement>('input[value=' + of + ']')!
  expect(level('local').disabled).toBe(true)
  expect(document.getElementById(level('local').getAttribute('aria-describedby')!)!.textContent).toMatch(/◈ Restricted.*SR-040/)
  expect(create(page.container).disabled).toBe(true)
  await click(level('restricted'))
  expect(page.text()).not.toContain('An open project is public')
  await click(create(page.container))
  expect(dialog()!.textContent).toContain('only who has access to the private repository')
  page.unmount()
})

it('SR-058 the dialog says before the second click that an open project is public and that the human key signs in the terminal', async () => {
  const page = await open()
  expect(page.text()).toContain('An open project is public: everybody can read its repository and this description')
  expect(page.text()).toContain(inputs.description.length + ' of 2000 characters')
  await click(create(page.container))
  for (const said of ['everybody: the repository and this description are public','with the human key, in the terminal']) expect(dialog()!.textContent).toContain(said)
  expect(dialog()!.textContent).not.toContain('recording key')
  page.unmount()
})

it('FR-199 FR-200 a prepared project opens the form with its values and the words of the model; what the human corrects is sent, never the prepared identifier', async () => {
  const [one] = (fixture('conversation.normal').data as Conversation).prepared
  const page = await open({...one.inputs, prepared:one.id})
  expect(page.text()).toContain('Why, in the words of a model' + one.reason)
  await type(page.container.querySelector('input'),'steel-plates')
  await click(create(page.container))
  expect(dialog()!.textContent).toContain(one.reason)
  await click(create(dialog()!))
  expect(posts(page.calls).map(call => [call.url,call.init!.body])).toEqual([['/v0/new-projects/steel-plates/open',JSON.stringify({description:one.inputs.description})]])
  page.unmount()
})

it.each([['expired','the prepared action is over: prepared more than 24 hours ago'], [undefined,'the prepared action was not found']])('FR-199 a prepared project that is %s offers no dialog, and an empty form instead', async (state,said) => {
  const conversation = fixture('conversation.normal'), [one] = conversation.data.prepared
  if (state) Object.assign(one,{state, why:'prepared more than 24 hours ago'})
  else conversation.data.prepared = []
  serve(url => url.endsWith('/manager') ? conversation : fixtureFor(url))
  const page = await render(<View route={{screen:'new-project', inputs:{...one.inputs, prepared:one.id}, query:''}}/>)
  expect(page.text()).toContain('✕ Unavailable · ' + said)
  expect(create(page.container).disabled).toBe(true)
  expect(page.container.querySelector('a[href="#/new-project"]')).not.toBeNull()
  page.unmount()
})

it('FR-161 a prepared action the core cannot read now is not taken for one that is over', async () => {
  serve(url => url.endsWith('/manager') ? {...failure('core','the state cannot be read'), outcome:'environment'} : fixtureFor(url))
  const page = await render(<View route={{screen:'new-project', inputs:{...inputs, prepared:'PRA-20261230T092700Z-0000c7'}, query:''}}/>)
  expect(page.text()).toContain('the state cannot be read')
  expect(page.text()).not.toContain('is over')
  expect(create(page.container).disabled).toBe(true)
  page.unmount()
})

it('FR-160 FR-200 "+ New project" in the top bar opens an empty form, also from a prepared one', async () => {
  serve(url => fixtureFor(url))
  location.hash = '#/new-project?name=plates&confidentiality=open&description=x'
  const page = await render(<App/>)
  const to = [...page.container.querySelectorAll<HTMLAnchorElement>('.head a')].find(node => node.textContent === '+ New project')!
  expect(to.getAttribute('href')).toBe('#/new-project')
  page.unmount()
  location.hash = to.getAttribute('href')!
  const empty = await render(<App/>)
  expect(empty.container.querySelector<HTMLInputElement>('main input')!.value).toBe('')
  empty.unmount()
})
