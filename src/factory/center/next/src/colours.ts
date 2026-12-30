// The colours of tokens.css as the browser resolves them for the theme that is on: a canvas knows no variable, so they are read
// from a button that wears the classes of style.css.
export type Colours = ReturnType<typeof colours>
const STATES = ['ok','attention','blocked','running','dim','invalid']

export function colours() {
  const probe = document.body.appendChild(document.createElement('button'))
  const of = (name:string) => { probe.className = name; return getComputedStyle(probe).color }
  const {borderTopColor:line, backgroundColor:panel, color:text} = getComputedStyle(probe)
  const found = {ground:getComputedStyle(document.body).backgroundColor, text, line, panel, dim:of('dim'), chosen:of('plain'), tone:Object.fromEntries(STATES.map(state => [state,of(state)])),
    mono:getComputedStyle(document.querySelector('code') ?? probe).fontFamily}
  probe.remove()
  return found
}
