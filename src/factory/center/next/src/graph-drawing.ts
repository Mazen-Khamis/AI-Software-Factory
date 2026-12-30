// The drawings of the engineering network and of the memory with Cytoscape.js (ADR-0028), a script of its own that only a screen with a
// graph loads. The table beside each says the same, so nothing here is needed to read or to use the screen.
import cytoscape,{type CytoscapeOptions,type StylesheetJson} from 'cytoscape'
import type {Colours} from './colours'
import type {Movable,Move,Paint} from './Drawing'
import {RISE,WORDS,type Placed} from './memory-places'
import {BOX,labelOf,stateOf,type Line,type Places} from './network'

// Cytoscape writes a style element unless one with this name exists, and the CSP refuses it; its one rule is in style.css.
const ITS_STYLE = '__________cytoscape_stylesheet'

// A view under the policy of the server: nothing in it can be dragged away from its place.
function open(options:CytoscapeOptions) {
  if (!document.getElementById(ITS_STYLE)) document.head.append(Object.assign(document.createElement('meta'),{id:ITS_STYLE}))
  return cytoscape({layout:{name:'preset', padding:24}, minZoom:.2, maxZoom:1.6, autoungrabify:true, boxSelectionEnabled:false, ...options})
}

// The memory (FR-201): the kind of a node is its shape, so that no colour is needed to tell it; words too small to read are left out.
const SHAPE = {project:'round-rectangle', requirement:'ellipse', decision:'diamond', finding:'triangle'} as const
const SIZE = {project:40, requirement:28, decision:24, finding:22}

function memoryStyle({ground,text,dim,line,panel,chosen,mono,tone}:Colours):StylesheetJson {
  return [
    {selector:'node', style:{'background-color':panel, 'border-width':2, 'border-color':dim, color:text, label:'data(label)', 'text-wrap':'wrap', 'text-max-width':WORDS + 'px',
      'text-justification':'left', 'text-halign':'right', 'text-valign':'center', 'text-margin-x':6, 'font-family':mono, 'font-size':14, 'line-height':1.25, 'min-zoomed-font-size':7,
      'text-background-color':ground, 'text-background-opacity':.8}},
    ...Object.entries(SHAPE).map(([kind,shape]) => ({selector:`node[kind="${kind}"]`, style:{shape, width:SIZE[kind as keyof typeof SIZE], height:SIZE[kind as keyof typeof SIZE]}})),
    {selector:'node[kind="project"]', style:{'background-color':chosen, 'border-color':chosen, 'font-size':17}},
    {selector:'node[severity="blocking"]', style:{'border-color':tone.invalid}},
    // From what a record belongs to down, along the space above its row, down to it.
    {selector:'edge', style:{width:1.5, 'line-color':line, 'curve-style':'taxi', 'taxi-direction':'downward', 'taxi-turn':-RISE, 'taxi-turn-min-distance':1, 'edge-distances':'node-position'}},
    {selector:'edge.near', style:{width:2.5, 'line-color':chosen}},
    {selector:'node.chosen', style:{'border-width':5, 'border-color':chosen, 'background-color':text}}
  ]
}

type Point = {x:number, y:number}
// Where one was in a drawing before it was drawn again, for a new record or another theme.
export type Held = {current?:{zoom:number, pan:Point}}
const PAN = 80                                               // px of one press of a button
const WAYS:Partial<Record<Move,Point>> = {left:{x:PAN, y:0}, right:{x:-PAN, y:0}, up:{x:0, y:PAN}, down:{x:0, y:-PAN}}

export const paintMemory = (nodes:(Placed & {label:string})[], edges:{from:string, to:string}[], choose:(id:string) => void, held:Held):Paint => (container,colours) => {
  const view = open({container, style:memoryStyle(colours), minZoom:.05, elements:[
    ...nodes.map(({id,label,kind,severity,x,y}) => ({data:{id,label,kind,severity}, position:{x,y}})),
    ...edges.map(({from,to}) => ({data:{source:to, target:from}}))
  ]})
  if (held.current) view.viewport(held.current)
  view.on('tap','node',event => choose(event.target.id()))
  return movable(view,held)
}

function movable(view:cytoscape.Core, held:Held):Movable {
  return {
    end() { held.current = {zoom:view.zoom(), pan:{...view.pan()}}; view.destroy() },
    move(to) {
      if (to === 'fit') view.fit(undefined,24)
      else if (to === 'in' || to === 'out') view.zoom({level:view.zoom() * (to === 'in' ? 1.25 : .8), renderedPosition:{x:view.width() / 2, y:view.height() / 2}})
      else view.panBy(WAYS[to]!)
    },
    choose(id) {
      view.elements().removeClass('chosen near')
      const node = id ? view.getElementById(id) : view.collection()
      if (node.empty()) return
      const {x,y} = node.addClass('chosen').renderedPosition()
      node.connectedEdges().addClass('near')
      const inside = (at:number, most:number) => at < 0 || at > most ? most / 2 - at : 0
      view.panBy({x:inside(x,view.width()), y:inside(y,view.height())})                    // moved only when it is out of sight
    }
  }
}

// The network (FR-202). The colour of a border says what the word in the node says; a dashed line is a link a tool found in the code.
function networkStyle({text,dim,line,panel,chosen,mono,tone}:Colours):StylesheetJson {
  return [
    {selector:'node', style:{shape:'round-rectangle', ...BOX, 'background-color':panel, 'border-width':1.5, 'border-color':dim, color:text, label:'data(label)',
      'text-wrap':'wrap', 'text-valign':'center', 'font-family':mono, 'font-size':12, 'line-height':1.3, 'min-zoomed-font-size':6}},
    ...Object.entries(tone).map(([name,colour]) => ({selector:`node[tone="${name}"]`, style:{'border-color':colour}})),
    {selector:'node.earlier', style:{'border-style':'dashed', color:dim}},
    {selector:'node.layer', style:{shape:'rectangle', width:1, height:1, 'background-opacity':0, 'border-width':0, color:dim, 'text-halign':'center', 'min-zoomed-font-size':0, events:'no'}},
    {selector:'edge', style:{width:1.25, 'line-color':line, 'target-arrow-color':line, 'target-arrow-shape':'triangle', 'arrow-scale':.8, 'curve-style':'round-segments',
      'edge-distances':'node-position', 'segment-weights':'data(weights)' as unknown as number[], 'segment-distances':'data(distances)' as unknown as number[], 'segment-radii':[8]}},
    {selector:'edge.derived', style:{'line-style':'dashed'}},
    {selector:'edge.near', style:{width:2.5, 'line-color':chosen, 'target-arrow-color':chosen, 'z-index':1}},
    {selector:'node.chosen', style:{'border-width':4, 'border-color':chosen, 'border-style':'solid'}}
  ]
}

// Cytoscape wants the turns of a line as parts of the way between its two nodes and distances from it.
function turnsOf({by}:Line, from:Point, to:Point) {
  const x = to.x - from.x, y = to.y - from.y, long = Math.hypot(x,y)
  return {weights:by.map(turn => ((turn.x - from.x) * x + (turn.y - from.y) * y) / long ** 2).join(' '),
    distances:by.map(turn => ((turn.y - from.y) * x - (turn.x - from.x) * y) / long).join(' ')}
}

const READABLE = .8                                          // the zoom below which the words of a node are hard to read

export const paintNetwork = ({nodes,layers,lines}:Places, choose:(id:string) => void, held:Held):Paint => (container,colours) => {
  const at = new Map(nodes.map(({node,x,y}) => [node.id,{x,y}]))
  const view = open({container, style:networkStyle(colours), minZoom:.05, elements:[
    ...layers.map(({name,x,y}) => ({data:{id:'layer ' + name, label:name.toUpperCase()}, position:{x,y}, classes:'layer'})),
    ...nodes.map(({node,x,y}) => ({data:{id:node.id, label:labelOf(node), tone:stateOf(node)?.tone}, position:{x,y}, classes:node.earlier ? 'earlier' : ''})),
    ...lines.map(line => ({data:{source:line.edge.from, target:line.edge.to, ...turnsOf(line,at.get(line.edge.from)!,at.get(line.edge.to)!)}, classes:line.edge.certainty}))
  ]})
  if (held.current) view.viewport(held.current)
  else {                                                     // the first look: words one can read, from the top left; "Fit" shows all of it
    const box = view.elements().boundingBox(), zoom = Math.min(1,Math.max(READABLE,(view.width() - 32) / box.w))
    view.viewport({zoom, pan:{x:16 - box.x1 * zoom, y:16 - box.y1 * zoom}})
  }
  view.on('tap','node',event => choose(event.target.id()))
  return movable(view,held)
}
