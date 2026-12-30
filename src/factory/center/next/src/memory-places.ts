// Where each node of the memory stands (FR-201): what hangs on a node stands below it and to its right, in rows as long as fits the
// shape of the canvas. The words stand to the right of their node and a line runs only between the rows, so no line crosses a word.
// The places follow from the records alone: the picture is the same at every load.
import type {Memory} from '../generated/memory'

export type Placed = Memory['nodes'][number] & {x:number, y:number}
export const WORDS = 160, TALL = {project:40, other:70}      // px: how wide the words are, how high a node with its words
export const LEFT = 20                                       // px from the left edge of a block to the middle of its node
export const RISE = TALL.other / 2 + 10                      // px a line runs above the middle of the node it leads to: between two rows
const WIDE = LEFT + 26 + WORDS, INDENT = 36, GAP = 20, BETWEEN = 44
const SHAPE = 1.5                                            // width by height of the canvas, about

type Block = {nodes:Placed[], width:number, height:number}

// The blocks one after the other in rows not longer than `limit`.
function rows(blocks:Block[], limit:number, gap:number):Block {
  const made:Block = {nodes:[], width:0, height:0}
  let x = 0, y = 0
  for (const {nodes,width,height} of blocks) {
    if (x && x + width > limit) { x = 0; y = made.height + gap }
    for (const node of nodes) made.nodes.push({...node, x:node.x + x, y:node.y + y})
    made.width = Math.max(made.width,x + width)
    made.height = Math.max(made.height,y + height)
    x += width + gap
  }
  return made
}

// The length of the rows that shows the whole at the largest scale: as long as the first block, the first two, …
function fitted(blocks:Block[], gap:number):Block {
  let best = rows(blocks,Infinity,gap), limit = -gap
  const size = ({width,height}:Block) => Math.max(width / SHAPE,height)
  for (const {width} of blocks) {
    limit += width + gap
    const tried = rows(blocks,limit,gap)
    if (size(tried) < size(best)) best = tried
  }
  return best
}

export function placesOf({nodes,edges}:Pick<Memory,'nodes'|'edges'>):Placed[] {
  const under = new Map<string|undefined,Memory['nodes']>(), parents = new Map(edges.map(({from,to}) => [from,to]))
  for (const node of [...nodes].sort((a,b) => (a.at ?? '').localeCompare(b.at ?? '') || a.id.localeCompare(b.id))) {      // the oldest first
    const parent = parents.get(node.id), beside = under.get(parent)
    if (beside) beside.push(node); else under.set(parent,[node])
  }
  const blockOf = (node:Memory['nodes'][number]):Block => {
    const tall = node.kind === 'project' ? TALL.project : TALL.other, below = fitted((under.get(node.id) ?? []).map(blockOf),GAP)
    return {nodes:[{...node, x:LEFT, y:tall / 2}, ...below.nodes.map(one => ({...one, x:one.x + INDENT, y:one.y + tall + GAP}))],
      width:Math.max(WIDE,below.nodes.length && INDENT + below.width), height:tall + (below.nodes.length && GAP + below.height)}
  }
  return fitted((under.get(undefined) ?? []).map(blockOf),BETWEEN).nodes
}
