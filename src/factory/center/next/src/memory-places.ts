// Where each node of the memory stands (FR-201): a project in the middle of what hangs on it, a requirement in the middle of what
// concerns it. The places follow from the records alone, so the picture is the same at every load, and a new record, which comes
// last, takes a free place and moves only what stands outside of it.
import type {Memory} from '../generated/memory'

export type Placed = Memory['nodes'][number] & {x:number, y:number}
export const ROOM = 144                                      // px between two nodes, their words included
const BETWEEN = 240                                          // px between the nodes of two projects
const GOLDEN = Math.PI * (3 - Math.sqrt(5)), STEP = 12       // each next one a golden angle further round, outwards in steps of 12 px

const turned = (nodes:Placed[], angle:number, out:number) => nodes.map(node => ({...node,
  x:Math.cos(angle) * (node.x + out) - Math.sin(angle) * node.y, y:Math.sin(angle) * (node.x + out) + Math.cos(angle) * node.y}))

// Sets the groups one after the other around `middle`, each turned outwards and as near as the ones before it leave room.
function around(middle:Placed[], groups:Placed[][], room:number, start = 0):Placed[] {
  return groups.reduce((placed,group,index) => {
    for (let out = placed.length ? room : 0;; out += STEP) {
      const tried = turned(group,start + index * GOLDEN,out)
      if (tried.every(one => placed.every(other => (one.x - other.x) ** 2 + (one.y - other.y) ** 2 >= room ** 2))) return [...placed,...tried]
    }
  },middle)
}

export function placesOf({nodes,edges}:Pick<Memory,'nodes'|'edges'>):Placed[] {
  const under = new Map<string|undefined,Memory['nodes']>(), parents = new Map(edges.map(({from,to}) => [from,to]))
  const oldestFirst = [...nodes].sort((a,b) => (a.at ?? '').localeCompare(b.at ?? '') || a.id.localeCompare(b.id))
  for (const node of oldestFirst) under.set(parents.get(node.id), [...under.get(parents.get(node.id)) ?? [], node])
  const groupOf = (node:Memory['nodes'][number]):Placed[] => around([{...node, x:0, y:0}], (under.get(node.id) ?? []).map(groupOf), ROOM)
  const [first = [],...others] = (under.get(undefined) ?? []).map(groupOf)
  return around(first,others,BETWEEN,Math.PI / 2)              // the second project below the first: a drawing is about as high as wide
}
