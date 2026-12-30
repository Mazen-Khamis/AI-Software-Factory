// The drawings of the engineering graph and of the memory with Cytoscape.js (ADR-0028), a script of its own that only a screen with a
// graph loads. The table beside each says the same, so nothing here is needed to read or to use the screen.
import cytoscape,{type CytoscapeOptions,type StylesheetJson} from 'cytoscape'
import type {Colours} from './colours'
import type {Move,Paint} from './Drawing'
import type {Arrow,Node} from './graph'
import {RISE,WORDS,type Placed} from './memory-places'

export type Drawn = {nodes:(Node & {label:string, size:number})[], arrows:Arrow[]}

// Cytoscape writes a style element unless one with this name exists, and the CSP refuses it; its one rule is in style.css.
const ITS_STYLE = '__________cytoscape_stylesheet'

function styleOf({text,dim,line,panel,chosen,tone,mono}:Colours):StylesheetJson {
  return [
    {selector:'node', style:{shape:'round-rectangle', width:164, height:68, 'background-color':panel, 'border-width':1.5, 'border-color':dim, color:text,
      label:'data(label)', 'text-wrap':'wrap', 'text-valign':'center', 'font-family':mono, 'font-size':'data(size)' as unknown as number, 'line-height':1.3}},
    ...Object.entries(tone).map(([state,colour]) => ({selector:`node[state="${state}"]`, style:{'border-color':colour}})),
    {selector:'node[state="earlier"]', style:{'border-style':'dashed', color:dim}},
    {selector:'edge', style:{width:1.5, 'line-color':line, 'target-arrow-color':line, 'target-arrow-shape':'triangle', 'curve-style':'bezier'}},
    {selector:'node.chosen', style:{'border-width':3, 'border-color':chosen}}
  ]
}

// A view under the policy of the server: nothing in it can be dragged away from its place.
function open(options:CytoscapeOptions) {
  if (!document.getElementById(ITS_STYLE)) document.head.append(Object.assign(document.createElement('meta'),{id:ITS_STYLE}))
  return cytoscape({layout:{name:'preset', padding:24}, minZoom:.2, maxZoom:1.6, autoungrabify:true, boxSelectionEnabled:false, ...options})
}

// Draws the graph; a click on a record chooses it.
export const paint = ({nodes,arrows}:Drawn, chosen:string, choose:(id:string) => void):Paint => (container,colours) => {
  const view = open({container, style:styleOf(colours), elements:[
    ...nodes.map(({id,label,size,state,x,y}) => ({data:{id,label,size,state}, position:{x,y}, classes:id === chosen ? 'chosen' : ''})),
    ...arrows.map(({from,to}) => ({data:{source:from, target:to}}))
  ]})
  view.on('tap','node',event => choose(event.target.id()))
  return () => view.destroy()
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

// Where one was in a drawing before it was drawn again, for a new record or another theme.
export type Held = {current?:{zoom:number, pan:{x:number, y:number}}}
const PAN = 80                                               // px of one press of a button
const WAYS:Partial<Record<Move,{x:number, y:number}>> = {left:{x:PAN, y:0}, right:{x:-PAN, y:0}, up:{x:0, y:PAN}, down:{x:0, y:-PAN}}

export const paintMemory = (nodes:(Placed & {label:string})[], edges:Arrow[], choose:(id:string) => void, held:Held):Paint => (container,colours) => {
  const view = open({container, style:memoryStyle(colours), minZoom:.05, elements:[
    ...nodes.map(({id,label,kind,severity,x,y}) => ({data:{id,label,kind,severity}, position:{x,y}})),
    ...edges.map(({from,to}) => ({data:{source:to, target:from}}))
  ]})
  if (held.current) view.viewport(held.current)
  view.on('tap','node',event => choose(event.target.id()))
  return {
    end() { held.current = {zoom:view.zoom(), pan:{...view.pan()}}; view.destroy() },
    move(to) {
      if (to === 'fit') view.fit(undefined,24)
      else if (to === 'in' || to === 'out') view.zoom({level:view.zoom() * (to === 'in' ? 1.25 : .8), renderedPosition:{x:view.width() / 2, y:view.height() / 2}})
      else view.panBy(WAYS[to]!)
    },
    choose(id) {
      view.elements().removeClass('chosen near')
      if (!id) return
      const node = view.getElementById(id).addClass('chosen'), {x,y} = node.renderedPosition()
      node.connectedEdges().addClass('near')
      if (x < 0 || y < 0 || x > view.width() || y > view.height()) view.center(node)       // moved only when it is out of sight
    }
  }
}
