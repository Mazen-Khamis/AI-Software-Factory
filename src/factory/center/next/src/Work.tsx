import type {Workflow} from '../generated/workflow'
import {useEffect,useState} from 'react'
import {request} from './data'
import sample from '../../../../../docs/03-architecture/spec/command-center/fixtures/workflow.normal.json'

export function Work({id,agents,preview,query,revision}:{
  id:string, agents:boolean, preview:boolean, query:string, revision:number
}) {
  const [work,set] = useState<Workflow>()
  const [error,fail] = useState(false)
  useEffect(() => {
    if (preview) {
      if (id === sample.data.project.id) set(sample.data as unknown as Workflow)
      else fail(true)
      return
    }
    const controller = new AbortController()
    request('workflow','projects/' + encodeURIComponent(id) + '/workflow' + query,{signal:controller.signal})
      .then(result => {set(result.data); fail(false)})
      .catch(() => { if (!controller.signal.aborted) fail(true) })
    return () => controller.abort()
  },[id,preview,query,revision])
  if (error) return <p>{id} · Workflow not available. Refresh to retry.</p>
  if (!work) return <p role="status">Loading {id}…</p>
  return <section><h2>{id}</h2>
    {agents ? work.agents.map(agent => <article key={agent.id}>
      <b>{agent.name}</b> · {agent.role}<details><summary>Runs</summary>
        <code>{agent.runs.join(', ') || 'No runs recorded'}</code></details></article>) :
      work.requirements.map(req => <article key={req.id}>
        <b>{req.statement}</b>
        {req.tasks.map(task => <details key={task.id}>
          <summary>{task.id} · {task.status}</summary>
          {task.stages.map(stage => <p key={stage.id}>
            <strong className={stage.state}>{stage.id.replaceAll('_',' ')} · {stage.state}</strong> — {stage.text}</p>)}
          <details><summary>Runs and records</summary><pre>{JSON.stringify(task.runs,null,2)}</pre></details>
        </details>)}
      </article>)}
    {!(agents ? work.agents : work.requirements).length && <p>No work recorded yet.</p>}
  </section>
}
