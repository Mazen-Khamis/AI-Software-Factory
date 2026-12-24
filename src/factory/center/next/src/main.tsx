import {createRoot} from 'react-dom/client'
import {App} from './App'
import './tokens.css'
import './style.css'

const root = createRoot(document.getElementById('root')!)
root.render(<App/>)
window.addEventListener('pagehide',() => root.unmount())
window.addEventListener('pageshow',event => { if (event.persisted) location.reload() })
