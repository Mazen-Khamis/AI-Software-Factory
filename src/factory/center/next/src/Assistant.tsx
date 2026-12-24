// The assistant (FR-170, IR-027): a question and its answer. It reads and explains; it cannot approve, sign or change anything.
// Never rendered in the public snapshot.
import {useState} from 'react'

export function Assistant() {
  const [question,edit] = useState('')
  const [answer,set] = useState('')
  const [busy,wait] = useState(false)
  async function ask() {
    wait(true)
    try {
      const response = await fetch('/v0/ask',{method:'POST', headers:{'Content-Type':'application/json','X-Factory-Ask':'1'},
        body:JSON.stringify({question,conversation:[],view:location.hash.split('?')[0] || '#/'})})
      const result = await response.json()
      set(result.outcome === 'done' ? result.data.answer : (result.error?.text ?? 'The assistant gave no answer.'))
    } catch { set('Assistant unavailable. Check the local server and try again.') }
    finally { wait(false) }
  }
  return <details><summary>Ask the assistant</summary>
    <label>Question<textarea value={question} maxLength={2000} onChange={event => edit(event.target.value)}/></label>
    <button type="button" disabled={busy || !question.trim()} onClick={ask}>Ask</button>
    <p role="status">{busy ? 'Asking…' : answer}</p></details>
}

