// The workflow of a project as a list: each requirement, its tasks with their seven stages, and the agents the records name.
import {useResource} from './data'
import {LastStop,Resource} from './shared'

export function Work({id,agents,query,revision,task}:{id:string, agents:boolean, query:string, revision:number, task?:string}) {
  const loaded = useResource('workflow', 'projects/' + encodeURIComponent(id) + '/workflow' + query, revision)
  return <section><h2>{agents ? 'Agents of ' : 'Workflows of '}{id}</h2>
    <Resource of={loaded} title={'Workflow of ' + id}>{work => <>
      {agents ? work.agents.map(agent => <article key={agent.id}>
        <b>{agent.name}</b> · {agent.role}<details><summary>Runs</summary>
          <code>{agent.runs.join(', ') || 'No runs recorded'}</code></details></article>) :
        work.requirements.map(req => <article key={req.id}>
          <b>{req.statement}</b>
          {req.tasks.map(entry => <details key={entry.id} open={entry.id === task || undefined}>
            <summary>{entry.id} · {entry.status}</summary>
            <LastStop of={entry.last_stop}/>
            {entry.stages.map(stage => <p key={stage.id}>
              <strong className={stage.state}>{stage.id.replaceAll('_',' ')} · {stage.state}</strong> — {stage.text}</p>)}
            <details><summary>Runs and records</summary><pre>{JSON.stringify(entry.runs,null,2)}</pre></details>
          </details>)}
        </article>)}
      {!(agents ? work.agents : work.requirements).length && <p className="dim">No work recorded yet.</p>}
      {work.unreadable.map(text => <p key={text} role="alert">{text}</p>)}
    </>}</Resource>
  </section>
}
