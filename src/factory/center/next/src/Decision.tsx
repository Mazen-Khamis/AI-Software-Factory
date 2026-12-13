import {useEffect,useState} from 'react'
import {request} from './data'
import type {Session} from '../generated/session'

export function Decision({project,run}:{project:string,run:string}) {
  const [session,set] = useState<Session>()
  const [reason,edit] = useState('')
  const [message,report] = useState('')
  const [busy,wait] = useState(false)
  useEffect(() => {
    request('session','projects/' + encodeURIComponent(project) + '/session')
      .then(result => set(result.data)).catch(() => report('Session not available'))
  },[project])
  async function decide(action:'approve'|'reject') {
    if (!session?.open || !confirm('Live · ' + action + ' ' + run + ' in ' + project +
      '? The core will sign this decision using the open session.')) return
    wait(true)
    const headers = new Headers({'X-Factory-Token':document.querySelector<HTMLMetaElement>('meta[name=factory-token]')?.content ?? ''})
    if (action === 'reject') headers.set('Content-Type','application/json')
    try {
      const result = await request('decision','changes/' + encodeURIComponent(run) + '/' + action,
        {method:'POST',headers,body:action === 'reject' ? JSON.stringify({reason}) : undefined})
      report(result.data.written ? 'Decision recorded. Refresh to see the result.' : 'No new decision recorded.')
      set(undefined)
    } catch (problem) {report(String(problem) + ' · Refresh and check the session.')}
    finally {wait(false)}
  }
  return <div>{session?.open && <>
    <p>{run} · Session until {session.valid_until} · {session.approvals_left} decisions left</p>
    <button disabled={busy} onClick={() => decide('approve')}>Approve live change</button>
    <label>Reason to reject<textarea maxLength={500} value={reason} onChange={event => edit(event.target.value)}/></label>
    <button disabled={busy || !reason.trim()} onClick={() => decide('reject')}>Reject live change</button>
  </>}<p role="status">{busy ? 'Recording…' : message}</p></div>
}
