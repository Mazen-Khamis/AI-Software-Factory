import {createRoot} from 'react-dom/client'
import {App} from './App'
import './style.css'

const root = createRoot(document.getElementById('root')!)
root.render(<App preview={new URLSearchParams(location.search).get('mode') === 'preview'}/>)
window.addEventListener('pagehide',() => root.unmount())
window.addEventListener('pageshow',event => { if (event.persisted) location.reload() })
