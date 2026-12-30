// The place of a drawing on a canvas (ADR-0028): its library is loaded when the screen opens, it is drawn again when the theme
// changes, and if that fails the page says so. The same data always stands in a table beside it.
import {useEffect,useRef,useState} from 'react'
import {colours,type Colours} from './colours'

export type Paint = (container:HTMLElement, colours:Colours) => () => void       // draws, and returns what ends the drawing

// `load` must stay the same function while the data stays the same.
export function Drawing({load,label,low}:{load:() => Promise<Paint>, label:string, low?:boolean}) {
  const container = useRef<HTMLDivElement>(null)
  const [failed,fail] = useState(false)
  useEffect(() => {
    let gone = false, stop:(() => void)|undefined
    const theme = new MutationObserver(() => { stop?.(); stop = undefined; start() })
    const start = () => load().then(paint => { if (gone) return; stop?.(); stop = paint(container.current!,colours()) }).catch(() => { if (!gone) fail(true) })
    theme.observe(document.documentElement,{attributeFilter:['data-theme']})
    start()
    return () => { gone = true; theme.disconnect(); stop?.() }
  },[load])
  if (failed) return <p role="alert">This could not be drawn. The table holds the same data.</p>
  return <div className={low ? 'drawing low' : 'drawing'} ref={container} role="img" aria-label={label + '; the table holds the same data'}/>
}
