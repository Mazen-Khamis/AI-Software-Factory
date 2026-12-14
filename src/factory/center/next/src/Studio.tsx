import {useEffect,useState} from 'react'
import {actions,simulate,type Step} from './future/api'
import {Command} from './Overview'

const prompts:Partial<Record<Step,string>> = {
  intent:'What would you like to change?', answers:'Your answer', reject:'Reason for a revision',
  decide:'Why retry?', add:'Folder path', remove:'Project ID', shipped:'Previous and factory commit IDs, separated by a space',
  pause:'Reason for the pause'
}
const consequential = ['approve','review','merge','decide','init','remove','open','close','pause','resume']
const needsTask = ['intent','answers','reject','approve','run']
const needsPlan = ['pause','resume']                      // a plan is paused and resumed with the recording key (RC-015, proposed)
const journey = ['intent','answers','approve','run','review','merge','done']
const stations = ['Goal','Questions','Draft','Run','Checks','Merge','Done']

export function command(step:Step,task:string,text:string,id:string) {
  if (/[‘’‚‛\u0000]/.test(text)) return
  const quote = "'" + text.replaceAll("'","''") + "'"
  const [before,factory] = text.trim().split(/\s+/)
  if (['review','merge'].includes(step) && !/^RUN-\d{8}T\d{6}Z-[a-f0-9]{6}$/.test(id)) return
  if (step === 'decide' && !/^BLK-\d{8}T\d{6}Z-[a-f0-9]{6}$/.test(id)) return
  if (needsPlan.includes(step) && !/^PLN-\d{8}T\d{6}Z-[a-f0-9]{6}$/.test(id)) return
  if (step === 'shipped' && !/^[a-f0-9]{40}\s+[a-f0-9]{40}$/.test(text.trim())) return
  if (needsTask.includes(step) && !/^TASK-\d{4}$/.test(task)) return
  if (prompts[step] && !text.trim()) return
  const commands = {
    intent:'intent ' + task + ' ' + quote, answers:'intent ' + task + ' --answers answers.md',
    reject:'intent ' + task + ' --reject --reason ' + quote, approve:'approve task ' + task + ' --from draft/' + task,
    run:'run ' + task, review:'approve change ' + id, merge:'merge ' + id,
    decide:'decide ' + id + ' retry --note ' + quote, init:'init', add:'projects add ' + quote,
    remove:'projects remove ' + quote, doctor:'doctor',open:'session open',close:'session close',
    shipped:'shipped --before ' + before + ' --factory ' + factory,done:'',
    pause:'plan pause ' + id + ' --reason ' + quote, resume:'plan resume ' + id
  }
  return 'factory ' + commands[step]
}

export function Studio({preview,track}:{preview:boolean,track?:(message:string) => void}) {
  const [step,select] = useState<Step>('intent')
  const [task,name] = useState(preview ? 'TASK-0004' : '')
  const [text,edit] = useState('')
  const [id,identify] = useState('')
  const [draft,write] = useState<string[]>([])
  const [busy,wait] = useState(false)
  const [message,set] = useState('')
  const [controller] = useState(() => new AbortController())
  useEffect(() => () => controller.abort(),[controller])
  const [title,label] = actions[step]
  const line = command(step,task,text,id)
  async function advance() {
    if (!preview || busy) return
    if (step === 'done') {write([]); select('intent'); set(''); track?.(''); return}
    if (consequential.includes(step) && !confirm('Preview only · Simulate “' + label + '” for ' + task + '? No real change will be made.')) return
    wait(true)
    track?.(label + '…')
    try {
      const result = await simulate(step,{task,text},controller.signal)
      if (text) write([...draft,text])
      set(result.message)
      track?.(result.next === 'done' ? result.message : actions[result.next][0])
      edit('')
      select(result.next)
    } catch { if (!controller.signal.aborted) set('Simulation failed. Try again.') }
    finally {wait(false)}
  }
  return <section className="studio">
    {(!preview || step === 'intent') && <label>{preview ? 'Choose a simulation' : 'Prepare a command'}<select disabled={busy} value={step} onChange={event => {
      select(event.target.value as Step); edit(''); identify('')
    }}>{Object.entries(actions).filter(([key]) => key !== 'done' &&
      (!preview || !['answers','approve','reject','run','review','merge'].includes(key))).map(([key,value]) =>
      <option key={key} value={key}>{value[1]}</option>)}</select></label>}
    {preview && <code>trusscalc / {task} · Preview only</code>}
    {preview && step !== 'intent' && <button disabled={busy} onClick={() => {
      select('intent'); write([]); edit(''); set(''); track?.('')
    }}>Reset preview</button>}
    {preview && (journey.includes(step) || step === 'reject') && (step !== 'done' || draft.length >= 2) &&
      <ol className="stations">{journey.map((key,index) =>
        <li key={key} aria-current={key === (step === 'reject' ? 'approve' : step) ? 'step' : undefined}>
          {stations[index]}</li>)}</ol>}
    <h2>{preview ? step === 'done' && draft.length < 2 ? 'Simulation complete' : title : label}</h2>
    {!preview && needsTask.includes(step) && <label>Task ID, for example TASK-0004
      <input value={task} onChange={event => name(event.target.value)}/></label>}
    {!preview && ['review','merge','decide',...needsPlan].includes(step) && <label>{step === 'decide' ? 'Blocker' : needsPlan.includes(step) ? 'Plan' : 'Run'} ID
      <input value={id} onChange={event => identify(event.target.value)}/></label>}
    {preview && draft.map((value,index) => <p key={index}><b>{['Goal','Expected result'][index] ?? 'Revision'}</b> · {value}</p>)}
    {preview && step === 'approve' && <p>Acceptance test · Follow the user journey above and check the expected result.
      The local signer would ask you to confirm the draft and the task separately.</p>}
    {preview && step === 'review' && <p>Changed 2 files · +31 −6 lines · $0.42 estimated. A session would sign this decision outside the browser.</p>}
    {prompts[step] && <label>{prompts[step]}<textarea disabled={busy} maxLength={step === 'reject' ? 500 : 4000}
      value={text} onChange={event => edit(event.target.value)}/></label>}
    {preview ? <>
      <button className="primary" onClick={advance} disabled={busy || (!!prompts[step] && !text.trim())}>
        Simulate · {label}</button>
      {step === 'approve' && <button disabled={busy} onClick={() => select('reject')}>Simulate revision</button>}
      <p role="status">{busy ? 'Simulating…' : message}</p>
    </> : <>
      <p>Not yet possible here. Run in PowerShell in the target project. The overview refreshes on server events.
        Recent activity below comes from the server. Terminal output is not available here.</p>
      {step === 'answers' && <p>Save your answer as answers.md in that folder first.</p>}
      {line ? <Command key={line} text={line}/> : <p>Fill in the required values to see the command.</p>}
    </>}
  </section>
}
