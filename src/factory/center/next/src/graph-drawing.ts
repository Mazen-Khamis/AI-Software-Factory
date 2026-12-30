// The drawing of the engineering graph with Cytoscape.js (ADR-0028), a script of its own that only the screen "Graph" loads. The
// table beside it says the same, so nothing here is needed to read or to use the screen.
import cytoscape,{type StylesheetJson} from 'cytoscape'
import type {Colours} from './colours'
import type {Paint} from './Drawing'
import type {Arrow,Node} from './graph'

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

// Draws the graph; a click on a record chooses it.
export const paint = ({nodes,arrows}:Drawn, chosen:string, choose:(id:string) => void):Paint => (container,colours) => {
  if (!document.getElementById(ITS_STYLE)) document.head.append(Object.assign(document.createElement('meta'),{id:ITS_STYLE}))
  const view = cytoscape({container, style:styleOf(colours), layout:{name:'preset', padding:24}, minZoom:.2, maxZoom:1.6, autoungrabify:true, boxSelectionEnabled:false,
    elements:[
      ...nodes.map(({id,label,size,state,x,y}) => ({data:{id,label,size,state}, position:{x,y}, classes:id === chosen ? 'chosen' : ''})),
      ...arrows.map(({from,to}) => ({data:{source:from, target:to}}))
    ]})
  view.on('tap','node',event => choose(event.target.id()))
  return () => view.destroy()
}
