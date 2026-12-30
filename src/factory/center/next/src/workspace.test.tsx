// The shell and the overview of SYNAPT (FR-160, FR-161, FR-201): the two levels, the state of every part, the counts, the folders
// and the memory with its list.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import type {Memory} from '../generated/memory'
import {App,View} from './App'
import {PartNotes,PartValue,ShowPlanned,partOf,type Part} from './Availability'
import {button,click,dialog,fixture,fixtureFor,posts,render,serve,type,type Cases} from './harness'
import {LEFT,RISE,TALL,WORDS,placesOf,type Placed} from './memory-places'
import {PROJECT,WORKSPACE,nameOf} from './navigation'
import {link,parse} from './route'

const drawn = vi.hoisted(() => ({end:vi.fn(), move:vi.fn(), choose:vi.fn()}))
const paint = vi.hoisted(() => vi.fn((..._:unknown[]) => () => drawn))
vi.mock('./graph-drawing',() => ({paintMemory:paint}))
beforeEach(() => { vi.clearAllMocks(); vi.stubGlobal('EventSource', class { close() {} }) })
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = ''; location.hash = '' })

async function open(hash:string, cases:Cases = {}, answer = (url:string) => fixtureFor(url,cases)) {
  const calls = serve(answer)
  location.hash = hash
  return {...await render(<App/>), calls}
}
const card = (container:Element, title:string) => [...container.querySelectorAll('section')].find(node => node.querySelector('h2')?.textContent?.startsWith(title))!
const names = (container:Element, where:string) => [...container.querySelectorAll(where)].map(node => node.textContent)

// ------------------------------------------------------------------- FR-160

it('FR-160 the two levels have the entries of the requirement, and the product name is SYNAPT', async () => {
  expect(WORKSPACE.map(one => one.name)).toEqual(['Overview','General Manager','Live Operations','Inbox','Agent Registry','Settings'])
  expect(PROJECT.map(one => one.name)).toEqual(['Overview','Engineering','Operations','Decisions'])
  const page = await open('#/')
  expect(page.container.querySelector('.brand')!.textContent).toBe('SYNAPT')
  expect(names(page.container,'.head .controls a')).toEqual(['Ask General Manager','+ New project'])
  page.unmount()
})

it.each(['general-manager','registry','connections','new-project','projects/trusscalc/network'])('FR-160 #/%s opens its screen, named in the navigation', async address => {
  const page = await open('#/' + address)
  expect(page.container.querySelector('h1')!.textContent).toBe(nameOf(address.split('/').at(-1)!))
  expect(page.container.querySelectorAll('.side nav [aria-current=page]')).toHaveLength(1)
  expect(page.container.querySelector('main')!.textContent!.length).toBeGreaterThan(150)
  page.unmount()
})

it('FR-167 the addresses of before lead to what took their place', () => {
  expect(parse('#/projects/trusscalc/manager-chat')).toMatchObject({screen:'project', project:'trusscalc'})
  expect(parse('#/settings').screen).toBe('connections')
  expect(parse('#/projects/trusscalc/settings').screen).toBe('settings')
})

it('FR-160 the factory appears as Factory Core when it is registered, under its own address', async () => {
  const portfolio = fixture('portfolio.normal'), [core] = portfolio.data.projects
  core.project = {...core.project, id:'factory', repository:'example-org/AI-Software-Factory'}
  const page = await open('#/projects/factory',{},url => url.endsWith('/portfolio') ? portfolio : fixtureFor(url))
  expect(page.container.querySelector('.side a[href="#/projects/factory"]')!.textContent).toBe('Factory Core')
  expect(page.container.querySelector('h1')!.textContent).toBe('Project Factory Core')
  page.unmount()
})

// ------------------------------------------------------------------- FR-161

const part = (state:Part['state'], reason:string|null = null) => ({state,reason})
it.each<[Part|undefined,string]>([[part('available'),'7'], [part('no_data','no run yet'),'○ No data · no run yet'], [part('unavailable','no answer'),'✕ Unavailable · no answer'],
  [part('unavailable','planned: no source yet'),'◌ PLANNED · no source yet'], [part('available','not complete: one is missing'),'7 ▲ Not complete · one is missing'],
  [part('available','an estimate'),'7 an estimate'], [undefined,'Loading…']])('FR-161 the part %o is shown as "%s"', async (of,said) => {
  const page = await render(<PartValue of={of}>7</PartValue>)
  expect(page.text()).toBe(said)
  page.unmount()
})

it('FR-161 a request that failed is Unavailable with its reason, never planned or no data', () => {
  expect(partOf({state:'error', text:'the core was stopped', next:null},'cost' as never)).toEqual(part('unavailable','the core was stopped'))
  expect(partOf({state:'loading'},'cost' as never)).toBeUndefined()
})

it('FR-161 one reason of several parts is said once, and the switch hides only what is planned', async () => {
  const notes = <PartNotes of={[['Tasks',part('unavailable','no clone')],['Runs',part('unavailable','no clone')],['Release',part('unavailable','planned: none')],['Plans',part('available')]]}/>
  const page = await render(<><ShowPlanned value={true}>{notes}</ShowPlanned><ShowPlanned value={false}>{notes}</ShowPlanned></>)
  expect(names(page.container,'li')).toEqual(['Tasks, Runs · ✕ Unavailable · no clone','Release · ◌ PLANNED · none','Tasks, Runs · ✕ Unavailable · no clone'])
  page.unmount()
})

it('FR-161 with the core stopped every part is Unavailable: no figure, no zero, nothing planned', async () => {
  const page = await open('#/',{},() => { throw Error('Failed to fetch') })
  expect(names(page.container,'.totals dd')).toEqual(Array(6).fill('✕ Unavailable'))
  const main = page.container.querySelector('main')!.textContent!
  expect(main).toContain('the local server does not answer (Failed to fetch)')
  expect(main).not.toMatch(/PLANNED|No data|\b0\b/)
  expect(page.container.querySelector('.side nav')!.textContent).toContain('✕ Unavailable')
  page.unmount()
})

it('FR-161 an empty workspace says No data and draws nothing', async () => {
  const portfolio = fixture('portfolio.normal')
  Object.assign(portfolio.data,{projects:[], totals:{projects:0, readable:0, waiting:0, blockers:0, by_status:{blocked:0, attention:0, ok:0, unknown:0}}})
  const page = await open('#/',{},url => url.endsWith('/portfolio') ? portfolio : fixtureFor(url,{memory:'empty', overview:'empty', inbox:'empty'}))
  expect(names(page.container,'.totals dd')).toEqual(['0','0','0','○ No data','○ No data','○ No data'])
  expect(card(page.container,'Projects').textContent).toContain('○ No data · no project is registered yet')
  expect(card(page.container,'Memory').textContent).toContain('no review has recorded a finding yet')
  expect(paint).not.toHaveBeenCalled()
  page.unmount()
})

// ------------------------------------------------------------------- FR-201

it('FR-201 every project is a folder that opens it, with its state, its requirements and its cost as the core sums them', async () => {
  const page = await open('#/')
  const folders = [...page.container.querySelectorAll('.folders>article')], rows = fixture('portfolio.normal').data.projects
  expect(folders.map(node => node.querySelector('h3 a')!.getAttribute('href'))).toEqual(rows.map((row:any) => '#/projects/' + row.project.id))
  expect(folders[0].textContent).toContain('▲ Attention')
  expect(folders[0].textContent).toContain('Requirements2Cost< 0.01 today · 0.32 this month')
  expect(folders[1].textContent).toContain('Cost0.00 today · no estimate this month')                    // no run today; no run of the month has an estimate
  expect(names(page.container,'.totals small')[1]).toBe('USD, estimated · 5 runs, 2 without an estimate')
  page.unmount()
})

it('FR-201 FR-161 a registered folder the core cannot read is a folder with the reason, and incomplete figures say so', async () => {
  const portfolio = fixture('portfolio.normal')
  portfolio.data.errors = [{folder:'C:/work/gone', code:'not_a_project', text:'C:/work/gone is not a Git repository'}, {folder:'C:/work/f', code:'factory_itself', text:'the clone of the factory'}]
  const page = await open('#/',{},url => url.endsWith('/portfolio') ? portfolio : fixtureFor(url,{memory:'partial'}))
  expect(names(page.container,'.folders>article').slice(2)).toEqual(['C:/work/gone✕ Unavailable C:/work/gone is not a Git repository','Factory Core✕ Unavailable the clone of the factory'])
  expect(page.container.querySelector('.totals+.notes')!.textContent).toContain('Requirements ·  ▲ Not complete · C:/work/beamcheck')
  page.unmount()
})

const memory = () => fixture('memory.normal').data as Memory

it('FR-201 the memory draws every node and edge of the core, and its list holds the same with source and age', async () => {
  const page = await open('#/'), {nodes,edges} = memory()
  expect(paint).toHaveBeenCalledOnce()
  expect((paint.mock.calls[0][0] as {id:string}[]).map(node => node.id).sort()).toEqual(nodes.map(node => node.id).sort())
  expect(paint.mock.calls[0][1]).toEqual(edges)
  const rows = names(card(page.container,'Memory'),'tbody tr')
  expect(rows).toHaveLength(nodes.length)
  nodes.forEach((node,index) => { for (const held of [node.text,node.source.path,node.at!.slice(0,10)]) expect(rows[index]).toContain(held) })
  page.unmount()
})

it('FR-201 a node chosen in the list is marked in the drawing, read beside it and leads to its record; nothing is drawn again', async () => {
  const page = await open('#/'), box = card(page.container,'Memory')
  for (const [ref,to] of [['trusscalc','#/projects/trusscalc'], ['REQ-0002','#/projects/trusscalc/traceability'],
    ['DEC-20261210T081500Z-6c0f2a','#/projects/beamcheck/tasks/TASK-0001/runs/RUN-20261209T221503Z-99b89c'], ['REV-20261202T151000Z-4b7e10#1','#/projects/trusscalc/engineering/tasks/TASK-0001']]) {
    const node = memory().nodes.find(one => one.ref === ref)!
    await click([...box.querySelectorAll('td button')].find(one => one.textContent === ref)!)
    expect(drawn.choose).toHaveBeenLastCalledWith(node.id)
    const beside = box.querySelector('[aria-live]')!
    expect(beside.textContent).toContain(node.text)
    expect(beside.querySelector('a')!.getAttribute('href')).toBe(to)
  }
  expect(paint).toHaveBeenCalledOnce()
  page.unmount()
})

it('FR-201 the keyboard moves in the drawing with buttons that say what they do', async () => {
  const page = await open('#/')
  for (const [name,to] of [['Zoom in','in'],['Move left','left'],['Show everything','fit']]) {
    await click(page.container.querySelector(`[aria-label="${name}"]`))
    expect(drawn.move).toHaveBeenLastCalledWith(to)
  }
  page.unmount()
})

it('FR-201 what is left out is said, and the memory of a project is asked for as its own', async () => {
  const own = fixture('memory.project')
  own.data.left_out.finding = 12
  const page = await open('#/projects/trusscalc',{},url => url.endsWith('/memory') ? own : fixtureFor(url))
  expect(page.calls.map(call => call.url)).toContain('/v0/projects/trusscalc/memory')
  expect(page.calls.map(call => call.url)).not.toContain('/v0/memory')
  expect(card(page.container,'Memory').textContent).toContain('Not shown, because they are older: 12 findings')
  expect((paint.mock.calls[0][0] as {project:string}[]).every(node => node.project === 'trusscalc')).toBe(true)
  page.unmount()
})

const many = (count:number):Pick<Memory,'nodes'|'edges'> => {
  const {nodes:[root,,first]} = memory()
  const nodes = [root, ...Array.from({length:count},(_,at) => ({...first, id:'trusscalc/REQ-' + at, at:'2026-12-01T' + String(1000 + at) + 'Z'}))]
  return {nodes, edges:nodes.slice(1).map(node => ({from:node.id, to:root.id, kind:'belongs_to'}))}
}

// The words of a node as a box, and the three pieces of the line that leads to it, as graph-drawing.ts draws them.
type Box = [left:number, top:number, right:number, bottom:number]
const wordsOf = ({x,y,kind}:Placed):Box => { const half = (kind === 'project' ? TALL.project : TALL.other) / 2; return [x - LEFT,y - half,x + 26 + WORDS,y + half] }
const lineTo = (from:Placed, to:Placed):Box[] => [[from.x,from.y,from.x,to.y - RISE], [Math.min(from.x,to.x),to.y - RISE,Math.max(from.x,to.x),to.y - RISE], [to.x,to.y - RISE,to.x,to.y]]
const meet = (a:Box, b:Box) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]

it.each<[string,Pick<Memory,'nodes'|'edges'>]>([['the fixture',memory()],['200 records of one project',many(200)]])('FR-201 %s: the same places at every load whatever the order, no words over others, no line through words', (_,graph) => {
  const places = placesOf(graph), at = (list:Placed[]) => new Map(list.map(node => [node.id,node]))
  expect(at(placesOf({nodes:[...graph.nodes].reverse(), edges:[...graph.edges].reverse()}))).toEqual(at(places))
  const over = places.flatMap((one,index) => places.slice(index + 1).filter(other => meet(wordsOf(one),wordsOf(other))).map(other => one.id + ' over ' + other.id))
  const crossed = graph.edges.flatMap(({from,to}) => lineTo(at(places).get(to)!,at(places).get(from)!).flatMap(piece =>
    places.filter(node => node.id !== from && node.id !== to && meet(piece,wordsOf(node))).map(node => from + ' through ' + node.id)))
  expect([...over,...crossed]).toEqual([])
})

it('FR-201 the drawing is wide like its canvas: few nodes stay readable, and 600 nodes are placed quickly', () => {
  const size = (graph:Pick<Memory,'nodes'|'edges'>) => {
    const boxes = placesOf(graph).map(wordsOf), of = (side:number) => boxes.map(box => box[side])
    return {width:Math.max(...of(2)) - Math.min(...of(0)), height:Math.max(...of(3)) - Math.min(...of(1))}
  }
  const few = size(memory())
  expect(14 * Math.min(692 / few.width,492 / few.height)).toBeGreaterThan(11)                          // px of the words in a window of 1440
  const start = performance.now(), {width,height} = size(many(600))
  expect(performance.now() - start).toBeLessThan(1000)
  expect(width / height).toBeGreaterThan(1.2)
  expect(width / height).toBeLessThan(1.9)
})

// ------------------------------------------------------------------- a new project

const inputs = {name:'plates', confidentiality:'open', description:'Checks steel plates & more.'}

it('FR-199 FR-200 the address of a new project carries its values, and no request and no other link holds them', async () => {
  const address = link({screen:'new-project', inputs, query:'?case=x'})
  expect(parse(address)).toEqual({screen:'new-project', inputs, query:'?case=x'})
  const page = await open(link({screen:'new-project', inputs}))
  expect([...page.container.querySelectorAll<HTMLInputElement>('main input, main textarea, main select')].map(node => node.value)).toEqual(['plates',inputs.description,'open'])
  expect(posts(page.calls)).toEqual([])
  expect(page.calls.map(call => call.url).join()).not.toContain('plates')
  expect(page.container.querySelector('.side')!.innerHTML).not.toContain('plates')
  page.unmount()
})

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
  expect(dialog()!.textContent).toContain('nothing was created and nothing was signed')
  expect(dialog()!.querySelector('.answer .command code')!.textContent).toContain('factory project create plates')
  page.unmount()
})

it.each([['GeneralManager','general-manager',undefined,'unconfigured','◈ Restricted · needs a key of the model'], ['OperationsManager','project','trusscalc','restricted','✕ Unavailable · the confidentiality of the project']])
('FR-161 the conversation of %s says why the manager does not answer', async (_,screen,project,conversation,said) => {
  serve(url => fixtureFor(url,{conversation}))
  const page = await render(<View route={{screen, project, query:''}}/>)
  expect(page.text()).toContain(said)
  expect(page.text()).toContain('○ No data · nothing was asked yet')
  page.unmount()
})
