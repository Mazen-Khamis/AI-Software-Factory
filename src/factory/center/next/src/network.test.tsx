// The engineering network of a project (FR-202): what each view shows, where it stands, the inspector with the content of a node, the
// list and the traceability with the same edges; each from the fixtures of the contract, and every value a field of the answer.
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import type {Network} from '../generated/network'
import {View} from './App'
import {ShowPlanned} from './Availability'
import {button,click,failure,fixture,fixtureFor,flush,render,serve} from './harness'
import {BOX,KINDS,labelOf,nameOf,placesOf,shownIn,type Node,type Places} from './network'
import {link,parse} from './route'

const paint = vi.hoisted(() => vi.fn((..._:unknown[]) => () => ({end() {}, move() {}, choose() {}})))
vi.mock('./graph-drawing',() => ({paintNetwork:paint, paintMemory:paint}))

const data = fixture('network.normal').data as Network
const nodeOf = (kind:string, more:(node:Node) => boolean = () => true) => data.nodes.find(node => node.kind === kind && more(node))!
const RUN = nodeOf('run',node => !node.earlier), KINDS_THERE = Object.keys(KINDS) as (keyof typeof KINDS)[]
// The server answers for the chosen node; the fixtures hold one example per kind.
const answers = (url:string, network = 'normal') => {
  const asked = /\/network\/([a-z]+)\./.exec(url)
  return asked ? fixture('network-node.' + asked[1]) : fixtureFor(url,{network})
}

async function open({node,view,network,planned = true}:{node?:string, view?:string, network?:string, planned?:boolean} = {}, answer = (url:string) => answers(url,network) as unknown) {
  const calls = serve(answer)
  const page = await render(<ShowPlanned value={planned}><View route={{screen:'network', project:'trusscalc', query:'', node, view}}/></ShowPlanned>)
  await flush()
  const list = async () => { const details = [...page.container.querySelectorAll('details')].find(one => one.querySelector('summary')!.textContent === 'The same as a list')!
    details.open = true; details.dispatchEvent(new Event('toggle')); await flush(); return [...details.querySelectorAll('tr:has(td)')] }
  return {...page, calls, list, inspector:() => page.container.querySelector('.inspector')!.textContent!}
}
const drawn = () => paint.mock.lastCall![0] as Places

beforeEach(() => { paint.mockClear() })
afterEach(() => { vi.unstubAllGlobals(); location.hash = '' })

it('FR-202 the layers stand from top to bottom in the order of the core, no node on another, at the same place every time', () => {
  const {nodes,layers} = placesOf(data,data.layers)
  expect(layers.map(layer => layer.name)).toEqual(data.layers.map(layer => layer.id))
  expect(layers.map(layer => layer.y)).toEqual(layers.map(layer => layer.y).sort((a,b) => a - b))
  const layerOf = (node:Node) => data.layers.findIndex(layer => layer.kinds.includes(node.kind))
  for (const one of nodes) for (const other of nodes) {
    if (layerOf(one.node) < layerOf(other.node)) expect(one.y).toBeLessThan(other.y)
    if (one !== other) expect(Math.abs(one.x - other.x) > BOX.width || Math.abs(one.y - other.y) > BOX.height).toBe(true)
  }
  expect(placesOf(data,data.layers)).toEqual(placesOf(data,data.layers))
})

it('FR-202 a layer that is too wide goes on in the next row, and 900 records are about as high as wide', () => {
  const many = {edges:[], nodes:Array.from({length:900},(_,index) => ({...RUN, id:'run.' + index}))}
  const {nodes} = placesOf(many,data.layers), size = (of:'x'|'y') => Math.max(...nodes.map(node => node[of]))
  expect(new Set(nodes.map(node => node.x + '/' + node.y)).size).toBe(900)
  expect(size('y') / size('x')).toBeLessThan(2.1)
  expect(size('y') / size('x')).toBeGreaterThan(.4)
})

it('FR-202 a line turns only in the gaps, so that it crosses no node it does not belong to', () => {
  const {nodes,lines} = placesOf(data,data.layers)
  expect(lines).toHaveLength(data.edges.length)
  const inside = ({x,y}:{x:number, y:number}) => nodes.some(node => Math.abs(node.x - x) < BOX.width / 2 && Math.abs(node.y - y) < BOX.height / 2)
  for (const {by} of lines) for (let at = 1; at < by.length; at++) for (let part = 0; part <= 20; part++)
    expect(inside({x:by[at - 1].x + (by[at].x - by[at - 1].x) * part / 20, y:by[at - 1].y + (by[at].y - by[at - 1].y) * part / 20})).toBe(false)
})

it('FR-202 a label has at most four lines that fit the node, with kind, title and state', () => {
  for (const node of data.nodes) {
    const lines = labelOf(node).split('\n')
    expect(lines.length).toBeLessThanOrEqual(4)
    for (const line of lines) expect(line.length).toBeLessThanOrEqual(24)
  }
  expect(labelOf(RUN)).toBe('Run 3f9a0c\nrun of TASK-0001,\nattempt 2\n● Merged')
})

it('FR-202 focus shows the nodes the core names for it, impact those the core says follow, each with the edges between them', async () => {
  for (const mode of ['focus','impact'] as const) {
    expect(shownIn(data,mode,RUN).nodes.map(node => node.id).sort()).toEqual([...RUN[mode]].sort())
    const page = await open({node:RUN.id, view:mode})
    expect(drawn().nodes.map(({node}) => node.id).sort()).toEqual([...RUN[mode]].sort())
    expect(drawn().lines.every(({edge}) => RUN[mode].includes(edge.from) && RUN[mode].includes(edge.to))).toBe(true)
    expect(await page.list()).toHaveLength(RUN[mode].length)
    page.unmount()
  }
})

it('FR-202 the list and the drawing hold the same nodes and edges of the answer, and a derived edge says so', async () => {
  const page = await open(), rows = await page.list()
  expect(drawn().nodes).toHaveLength(data.nodes.length)
  expect(drawn().lines.map(({edge}) => edge)).toEqual(data.edges)
  expect(rows).toHaveLength(data.nodes.length)
  const links = (cell:number) => rows.flatMap(row => [...row.querySelectorAll('td')[cell].querySelectorAll('a')])
  expect([links(3).length,links(4).length]).toEqual([data.edges.length,data.edges.length])
  expect(rows.filter(row => row.textContent!.includes('used by · derived, extracted'))).toHaveLength(2)          // at both ends
  page.unmount()
})

it('FR-120 FR-202 the traceability has the nodes of each task by layer, and names a requirement without a task', async () => {
  const more = fixture('network.normal')
  more.data.nodes.push({...nodeOf('requirement'), id:'requirement.REQ-0009', ref:'REQ-0009', tasks:[]})
  const page = await open({},url => url.endsWith('/network') ? more : answers(url))
  const rows = [...page.container.querySelectorAll('.trace tbody tr')], of = (id:string) => rows.find(row => row.textContent!.includes(id))!
  for (const node of data.nodes.filter(node => node.tasks.includes('TASK-0001'))) expect(of('TASK-0001').textContent).toContain(nameOf(node))
  expect(of('TASK-0003').textContent).not.toContain('Evidence')
  expect(of('REQ-0009').textContent).toContain('▲ No task')
  page.unmount()
})

// ---------------------------------------------------------------- the inspector

// Every text, number and address of the content, as the page writes it.
const said = (value:unknown):string[] => typeof value === 'string' ? [value.replace(/\b(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)Z/g,'$1 $2 UTC')] : typeof value === 'number' ? [String(value)] :
  Array.isArray(value) ? value.flatMap(said) : value && typeof value === 'object' ? Object.entries(value).flatMap(([name,held]) => ['url','diff_url','job_url','verification_url','signed_by'].includes(name) ? [] : said(held)) : []

it.each(KINDS_THERE)('FR-202 the inspector shows all that the core reads of a %s, and the state of every part', async kind => {
  const node = nodeOf(kind,one => !one.earlier), page = await open({node:node.id}), {content,parts} = fixture('network-node.' + kind).data
  expect(page.calls.filter(call => call.url === '/v0/projects/trusscalc/network/' + node.id)).toHaveLength(1)
  const inspector = page.container.querySelector('.inspector')!, titles = [...inspector.querySelectorAll('a')].map(one => one.title), text = (inspector.textContent! + titles.join(' ')).toLowerCase()
  const {kind:_,...held} = content
  for (const value of said(held)) if (value !== 'none' && value !== 'claude-code') {
    const forms = [value, value.replaceAll('_',' '), value.slice(0,7), Number(value).toFixed(2)]
    expect(forms.some((form,at) => (at < 2 || (at === 2 ? /^[0-9a-f]{40}$/ : /^\d/).test(value) || value.startsWith('sha256')) && text.includes(form.toLowerCase())), kind + ': ' + value).toBe(true)
  }
  for (const part of Object.values(parts) as {reason:string|null}[]) if (part.reason) expect(text).toContain(part.reason.replace(/^planned: /,'').toLowerCase())
  for (const one of inspector.querySelectorAll('a')) expect(one.getAttribute('href')).toMatch(/^(#\/projects\/trusscalc\/|https:\/\/github\.com\/)/)
  page.unmount()
})

it('FR-202 a change names its files with the lines added and deleted, the diff on GitHub, and leads to its file, task and run', async () => {
  const node = nodeOf('change',one => !one.earlier), page = await open({node:node.id}), links = [...page.container.querySelectorAll('.inspector a')].map(one => one.getAttribute('href'))
  expect(page.inspector()).toContain('+64')
  expect(page.inspector()).toContain('−12')
  expect(links).toContain(fixture('network-node.change').data.content.diff_url)
  for (const other of [nodeOf('file').id,'task.TASK-0001',RUN.id]) expect(links).toContain(link({screen:'network', project:'trusscalc', node:other}))
  page.unmount()
})

it('SR-055 FR-202 a text of a record is text: no markup of it runs, and no address but one of GitHub is a link', async () => {
  const review = fixture('network-node.change')
  review.data.content.commits[0].subject = '<img src=x onerror=alert(1)><b>bold</b>'
  review.data.content.diff_url = 'https://evil.example/compare'
  const page = await open({node:nodeOf('change').id},url => /\/network\/change/.test(url) ? review : answers(url))
  expect(page.inspector()).toContain('<img src=x onerror=alert(1)><b>bold</b>')
  expect(page.container.querySelectorAll('.inspector img, .inspector b, a[href*="evil"]')).toHaveLength(0)
  page.unmount()
})

it('FR-202 a long text is folded, and what the core cut is said with its amount', async () => {
  const test = fixture('network-node.test')
  test.data.content.text = 'x = 1\n'.repeat(400)
  test.data.cut = {text:1234}
  const page = await open({node:nodeOf('test').id},url => /\/network\/test/.test(url) ? test : answers(url))
  expect(page.container.querySelector('.inspector details')!.hasAttribute('open')).toBe(false)
  expect(page.inspector()).toContain('Left out: text 1234')
  page.unmount()
})

it('FR-161 the inspector loads, fails with the reason of the core, and names a node the network does not have without asking for it', async () => {
  const waiting = await open({node:RUN.id},url => /\/network\//.test(url) ? new Promise(() => {}) : answers(url))
  expect(waiting.inspector()).toContain('Loading What it holds…')
  waiting.unmount()
  const failed = await open({node:RUN.id},url => /\/network\//.test(url) ? failure('unreadable','the record cannot be read') : answers(url))
  expect(failed.inspector()).toContain('✕ Unavailable')
  expect(failed.inspector()).toContain('the record cannot be read')
  expect(failed.inspector()).not.toMatch(/PLANNED|No data/)
  failed.unmount()
  const unknown = await open({node:'task.TASK-0099', view:'focus'})
  expect(unknown.inspector()).toContain('The network has no node task.TASK-0099')
  expect(unknown.calls.some(call => call.url.includes('/network/'))).toBe(false)
  expect(drawn().nodes).toHaveLength(data.nodes.length)
  unknown.unmount()
})

// ---------------------------------------------------------------- states and address

it('FR-161 architecture and release are planned with the reason of the core, and leave with "Show planned"', async () => {
  const page = await open()
  for (const name of ['architecture','release'] as const) expect(page.text()).toContain('◌ PLANNED · ' + data.parts[name]!.reason!.replace('planned: ',''))
  page.unmount()
  const without = await open({planned:false})
  expect(without.text()).not.toContain('PLANNED')
  without.unmount()
})

it('FR-161 an empty network says per part why it is empty, a partial one what is missing, a refused one the reason', async () => {
  const empty = await open({network:'empty'})
  expect(empty.text()).toContain('○ No data · no requirement is on the default branch yet')
  expect(paint).not.toHaveBeenCalled()
  empty.unmount()
  const partial = await open({network:'partial'}), {parts,cut} = fixture('network.partial').data
  for (const part of Object.values(parts) as {reason:string|null}[]) if (part.reason) expect(partial.text()).toContain(part.reason.replace(/^(planned|not complete): /,''))
  for (const [kind,count] of Object.entries(cut)) expect(partial.text()).toContain(count + ' × ' + kind)
  partial.unmount()
  const refused = await open({network:'error'})
  expect(refused.container.querySelector('[role=alert]')!.textContent).toContain('a commit is not signed by a listed key')
  refused.unmount()
})

it('FR-167 the view and the node stand in the address; the addresses of the graph and the traceability lead here', async () => {
  const route = {screen:'network', project:'trusscalc', node:RUN.id, view:'impact', query:''}
  expect(parse(link(route))).toEqual(route)
  for (const old of ['graph','traceability']) expect(parse('#/projects/trusscalc/' + old).screen).toBe('network')
  expect(parse('#/projects/trusscalc/graph/tasks/TASK-0001')).toMatchObject({screen:'network', task:'TASK-0001'})
  const page = await open({node:RUN.id, view:'impact'})
  expect(page.container.querySelector('nav [aria-current=true]')!.textContent).toBe('Impact')
  ;(paint.mock.lastCall![1] as (id:string) => void)('task.TASK-0001')                   // a click in the drawing
  expect(location.hash).toBe('#/projects/trusscalc/network/nodes/task.TASK-0001/views/impact')
  page.unmount()
})

it('QR-024 every node is reached by a link of the list, the drawing is moved by buttons, and it says so when it cannot be drawn', async () => {
  const page = await open(), hrefs = (await page.list()).map(row => row.querySelector('a')!.getAttribute('href'))
  expect(hrefs).toEqual(data.layers.flatMap(layer => data.nodes.filter(node => layer.kinds.includes(node.kind))).map(node => link({screen:'network', project:'trusscalc', node:node.id})))
  for (const name of ['+','−','Fit']) await click(button(page.container,name))
  page.unmount()
  paint.mockImplementationOnce(() => { throw Error('no canvas') })
  const failed = await open()
  expect(failed.container.querySelector('[role=alert]')!.textContent).toContain('could not be drawn')
  failed.unmount()
})
