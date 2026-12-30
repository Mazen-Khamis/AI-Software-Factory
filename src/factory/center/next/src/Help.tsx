// The help of a screen: a small "?" beside its title opens the dock, which says what the screen shows and takes a question to the
// assistant (FR-170). The dock follows the screen; Escape closes it. The public view has neither (FR-166).
import {useEffect,useRef,useState} from 'react'
import {Assistant} from './Assistant'
import {useShowPlanned} from './Availability'
import {readOnly} from './data'
import {NO_SCREEN,helpTexts} from './help-texts'
import {unbuilt} from './navigation'

export function useHelp(screen:string, title:string) {
  const [open,show] = useState(false)
  const button = useRef<HTMLButtonElement>(null), dock = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!open) return
    dock.current?.focus()
    const close = (event:KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return       // a dialog or a tooltip has taken it
      if (dock.current?.contains(document.activeElement)) button.current?.focus()
      show(false)
    }
    window.addEventListener('keydown',close)
    return () => window.removeEventListener('keydown',close)
  },[open])
  if (readOnly) return {}
  return {
    button:<button ref={button} type="button" className="help" aria-label="Help for this screen" aria-expanded={open} aria-controls="help" onClick={() => show(!open)}>?</button>,
    dock:<aside ref={dock} id="help" className="dock" aria-label="Help" tabIndex={-1} hidden={!open}><HelpText screen={screen} title={title}/><Assistant/></aside>
  }
}

function HelpText({screen,title}:{screen:string, title:string}) {
  const shown = useShowPlanned() || !Object.hasOwn(unbuilt,screen)
  const text = shown && Object.hasOwn(helpTexts,screen) ? helpTexts[screen] : NO_SCREEN
  return <div className="about"><h2>{title}</h2>{text.map(sentence => <p key={sentence}>{sentence}</p>)}</div>
}
