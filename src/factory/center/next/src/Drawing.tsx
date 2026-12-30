// The place of a drawing on a canvas (ADR-0028): its library is loaded when the screen opens, it is drawn again when the theme
// changes, and if that fails the page says so. The same data always stands in a table beside it.
import {useEffect,useRef,useState} from 'react'
import {colours,type Colours} from './colours'

const MOVES = {in:['+','Zoom in'], out:['−','Zoom out'], left:['←','Move left'], right:['→','Move right'], up:['↑','Move up'], down:['↓','Move down'], fit:['Fit','Show everything']} as const
export type Move = keyof typeof MOVES
// A drawing one can move in and choose from, without drawing it again: what is on the screen stays where it is.
export type Movable = {end:() => void, move:(to:Move) => void, choose:(id?:string) => void}
export type Paint = (container:HTMLElement, colours:Colours) => (() => void)|Movable       // draws, and returns what ends the drawing

// `load` must stay the same function while the data stays the same. `movable`: the paint returns a Movable, and the page gives its
// moves as buttons, for the keyboard; `chosen` is what it marks.
export function Drawing({load,label,low,movable,chosen}:{load:() => Promise<Paint>, label:string, low?:boolean, movable?:boolean, chosen?:string}) {
  const container = useRef<HTMLDivElement>(null), drawn = useRef<Movable>(undefined), mark = useRef(chosen)
  const [failed,fail] = useState(false)
  useEffect(() => { mark.current = chosen; drawn.current?.choose(chosen) },[chosen])
  useEffect(() => {
    let gone = false, stop:(() => void)|undefined
    const end = () => { stop?.(); stop = undefined; drawn.current = undefined }
    const theme = new MutationObserver(() => { end(); start() })
    const start = () => load().then(paint => {
      if (gone) return
      end()
      const made = paint(container.current!,colours())
      stop = typeof made === 'function' ? made : made.end
      if (typeof made !== 'function') { drawn.current = made; made.choose(mark.current) }
    }).catch(() => { if (!gone) fail(true) })
    theme.observe(document.documentElement,{attributeFilter:['data-theme']})
    start()
    return () => { gone = true; theme.disconnect(); end() }
  },[load])
  if (failed) return <p role="alert">This could not be drawn. The table holds the same data.</p>
  const place = <div className={low ? 'drawing low' : 'drawing'} ref={container} role="img" aria-label={label + '; the table holds the same data'}/>
  if (!movable) return place
  return <div className="movable">{place}<div className="moves" role="group" aria-label={'Move in ' + label}>{(Object.keys(MOVES) as Move[]).map(to =>
    <button key={to} type="button" aria-label={MOVES[to][1]} title={MOVES[to][1]} onClick={() => drawn.current?.move(to)}>{MOVES[to][0]}</button>)}</div></div>
}
