import {useState} from 'react'
import {request} from './data'
import {command} from './Studio'
import {Command} from './Overview'

function PrepareChange() {
  const [task,name] = useState('')
  const [goal,edit] = useState('')
  const line = command('intent',task,goal,'')
  return <details><summary>Prepare a change</summary>
    <p>Run in PowerShell in your project. Nothing is sent here.</p>
    <label>New task ID<input placeholder="TASK-0001" value={task} onChange={event => name(event.target.value)}/></label>
    <label>Change request<textarea maxLength={4000} value={goal} onChange={event => edit(event.target.value)}/></label>
    {line ? <Command key={line} text={line}/> : <p>Enter a task ID and a change request. Use straight quotes.</p>}
    <button onClick={() => {name(''); edit('')}}>Dismiss</button>
  </details>
}

export function Assistant({preview}:{preview:boolean}) {
  const [question,edit] = useState('')
  const [answer,set] = useState('')
  const [busy,wait] = useState(false)
  async function ask() {
    if (preview) return set('Open Decisions to review waiting work, or Start work to try a draft.')
    wait(true)
    try {
      const result = await request('ask','ask',{method:'POST',
        headers:{'Content-Type':'application/json','X-Factory-Ask':'1'},
        body:JSON.stringify({question,conversation:[],view:location.hash.split('?')[0] || '#/'})})
      set(result.data.answer)
    } catch { set('Assistant unavailable. Check the local server and try again.') }
    finally { wait(false) }
  }
  return <details><summary>Ask the assistant</summary>
    {!preview && <PrepareChange/>}
    <label>Question<textarea value={question} onChange={event => edit(event.target.value)}/></label>
    <button disabled={busy || !question.trim()} onClick={ask}>{preview ? 'Simulate question' : 'Ask live'}</button>
    <p role="status">{busy ? 'Asking…' : answer}</p></details>
}
