// The workflow of a project as a list: each requirement, its tasks with their seven stages, and the agents the records name.
import {readOnly,useResource} from './data'
import type {Workflow} from '../generated/workflow'
import {AgentJob,JobNow,Known,NextStep,OnGitHub,Ordered} from './Run'
import {LastStop,Resource,Said,Value,short} from './shared'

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
            {!readOnly && <div>Next · <NextStep of={entry.next}/><JobNow of={entry.job} refusal={entry.refusal}/></div>}
            <LastStop of={entry.last_stop}/>
            {entry.stages.map(stage => <p key={stage.id}>
              <strong className={stage.state}>{stage.id.replaceAll('_',' ')} · {stage.state}</strong> — <Said text={stage.text}/></p>)}
            {entry.runs.map(run => <WorkRun key={run.run} run={run}/>)}
            <details><summary>Runs and records</summary><pre>{JSON.stringify(readOnly ? entry.runs.map(publicRun) : entry.runs,null,2)}</pre></details>
          </details>)}
        </article>)}
      {!(agents ? work.agents : work.requirements).length && <p className="dim">No work recorded yet.</p>}
      {work.unreadable.map(text => <p key={text} role="alert">{text}</p>)}
    </>}</Resource>
  </section>
}

type Run = Workflow['requirements'][number]['tasks'][number]['runs'][number]

function WorkRun({run}:{run:Run}) {
  return <section><p><Value of={run.run}/> · <strong className={run.outcome}>{run.outcome}</strong></p><Ordered of={run}/>
    {!readOnly && <><div>Next · <NextStep of={run.next}/><JobNow of={run.job} refusal={run.refusal}/></div><div>Agent job · <AgentJob of={run.agent_job}/></div></>}
    <p>Commit · <Known of={run.implementation_commit} why={run.not_yet?.head} format={short}/></p><OnGitHub of={run.github}/></section>
}

// The data of a run without what a public view does not say (FR-166); the export leaves it out already.
const publicRun = ({next:_next, job:_job, refusal:_refusal, agent_job:_agent, github:_github, ...run}:Run) => run
