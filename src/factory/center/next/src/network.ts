// The engineering network of a project as the page draws it (FR-202): which nodes a view shows, what they are called and where they
// stand. The core gives the nodes, the edges, the layers and per node what focus and impact show; nothing is derived here.
import type {Network} from '../generated/network'
import {PLAN_STATES} from './Plans'
import {PHASES} from './Run'
import {shapeOf} from './shared'

export type Node = Network['nodes'][number]
export type Edge = Network['edges'][number]
export type Kind = Node['kind']
export type Graph = {nodes:Node[], edges:Edge[]}
export type Mode = 'overview'|'focus'|'impact'
export const KINDS:Record<Kind,string> = {requirement:'Requirement', task:'Task', plan:'Plan', change:'Change', file:'File', test:'Test', run:'Run',
  evidence:'Evidence', review:'Review', decision:'Decision', merge:'Merge'}

export function shownIn({nodes,edges}:Graph, mode:Mode, chosen?:Node):Graph {
  if (mode === 'overview' || !chosen) return {nodes,edges}
  const kept = new Set(chosen[mode])
  return {nodes:nodes.filter(node => kept.has(node.id)), edges:edges.filter(({from,to}) => kept.has(from) && kept.has(to))}
}

// The state of a node in the word, the shape and the tone of the other screens; undefined where the core gives none.
const TONES:Record<string,string> = {'■':'blocked', '▲':'attention', '●':'ok', '◇':'dim'}
export function stateOf({kind,state}:Node):{word:string, tone:string}|undefined {
  if (state === null) return undefined
  if (kind === 'plan' && Object.hasOwn(PLAN_STATES,state)) return PLAN_STATES[state as keyof typeof PLAN_STATES]
  if ((kind === 'run' || kind === 'change') && Object.hasOwn(PHASES,state)) {
    const [word,tone] = PHASES[state as keyof typeof PHASES]
    return {word,tone}
  }
  const said = state.replaceAll('_',' '), shape = shapeOf(said)
  return {word:shape + ' ' + said, tone:TONES[shape]}
}

// A record by the end of its identifier, a commit by its beginning: short enough for a node and a cell; the whole one is in the inspector.
export function nameOf({kind,ref}:Pick<Node,'kind'|'ref'>) {
  if (kind === 'file' || kind === 'test') return ref.split('/').at(-1)!
  if (/^[0-9a-f]{40}$/.test(ref)) return KINDS[kind] + ' ' + ref.slice(0,7)
  return /Z-\w+$/.test(ref) ? KINDS[kind] + ' ' + ref.split('-').at(-1) : ref
}

const LETTERS = 24                                           // of one line in a node
const cut = (text:string, most = LETTERS) => text.length > most ? text.slice(0,most - 1).trimEnd() + '…' : text

// Two lines of the title, broken between words; what does not fit is cut, and said so by a sign.
function twoLines(title:string) {
  const words = title.split(' ')
  let first = words.shift()!
  while (words.length && (first + ' ' + words[0]).length <= LETTERS) first += ' ' + words.shift()
  return [cut(first), cut(words.join(' '))]
}

export function labelOf(node:Node) {
  const path = node.kind === 'file' || node.kind === 'test', folder = node.ref.split('/').slice(0,-1).join('/')
  const lines = path ? [KINDS[node.kind], cut(nameOf(node)), folder.length > LETTERS ? '…' + folder.slice(1 - LETTERS) : folder] : [nameOf(node), ...twoLines(node.title)]
  return [...lines, cut(stateOf(node)?.word ?? '')].filter(Boolean).join('\n')
}

// ---------------------------------------------------------------- places

export const BOX = {width:184, height:74}
const ACROSS = BOX.width + 40, DOWN = BOX.height + 38      // px between the middles of two columns and two rows
const BESIDE = 76                                            // px from the first column to the middle of the name of a layer
const LANES = 5, LANE = 5                                    // the lines of one node run beside those of another, not on them
type Point = {x:number, y:number}
export type Placed = Point & {node:Node}
export type Line = {edge:Edge, by:Point[]}                   // `by`: where the line turns
export type Places = {nodes:Placed[], layers:(Point & {name:string})[], lines:Line[]}

// Three nodes beside each other, and twice as many as long as the network were much higher than wide. So a new record moves nothing
// but what stands below it, until the network has outgrown its width.
function columnsFor(layers:Node[][]) {
  const rows = (columns:number) => layers.reduce((sum,layer) => sum + Math.ceil(layer.length / columns), 0)
  let columns = 3
  while (rows(columns) * DOWN > columns * ACROSS * 2) columns *= 2
  return columns
}

// The layers from top to bottom in the order of the core; one that is too wide goes on in the next row.
export function placesOf({nodes,edges}:Graph, layers:Network['layers']):Places {
  const held = layers.map(({id,kinds}) => ({id, nodes:nodes.filter(node => kinds.includes(node.kind))})).filter(layer => layer.nodes.length)
  const columns = columnsFor(held.map(layer => layer.nodes)), at = new Map<string,Placed & {row:number, lane:number}>(), names:Places['layers'] = []
  let row = 0
  for (const layer of held) {
    names.push({name:layer.id, x:-BOX.width / 2 - BESIDE, y:row * DOWN})
    layer.nodes.forEach((node,index) => {
      const down = row + Math.floor(index / columns)
      at.set(node.id,{node, row:down, lane:(at.size % LANES - (LANES - 1) / 2) * LANE, x:index % columns * ACROSS, y:down * DOWN})
    })
    row += Math.ceil(layer.nodes.length / columns)
  }
  const lines = edges.flatMap(edge => {
    const from = at.get(edge.from), to = at.get(edge.to)
    return from && to ? [{edge, by:turnsOf(from,to)}] : []
  })
  return {nodes:[...at.values()].map(({node,x,y}) => ({node,x,y})), layers:names, lines}
}

// A line runs in the gaps between the rows and the columns, so that it never seems to belong to a node it only passes.
function turnsOf(from:Point & {row:number, lane:number}, to:Point & {row:number}):Point[] {
  const leaves = from.y + (to.row < from.row ? -1 : 1) * DOWN / 2 + from.lane, arrives = to.y + (to.row > from.row ? -1 : 1) * DOWN / 2 + from.lane
  if (Math.abs(leaves - arrives) < 1) return [{x:from.x, y:leaves}, {x:to.x, y:arrives}]
  const gap = Math.max(from.x,to.x) - ACROSS / 2 + from.lane       // beside the further of the two, on its inner side
  return [{x:from.x, y:leaves}, {x:gap, y:leaves}, {x:gap, y:arrives}, {x:to.x, y:arrives}]
}
