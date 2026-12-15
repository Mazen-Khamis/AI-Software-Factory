import type {Picture} from './data'
import {Decision} from './Decision'
import type {Inbox} from '../generated/inbox'
import type {Proposals as ProposalsData} from '../generated/proposals'
import {useState} from 'react'

const lights = {
  green:'● OK', yellow:'▲ Attention', red:'■ Blocked', grey:'◇ Unknown',
  ok:'● OK', attention:'▲ Attention', blocked:'■ Blocked', unknown:'◇ Unknown'
}
const actions = {approve_change:'Review change', approve_states:'Review task',
  blocker:'Resolve blocker', merge:'Merge change', open_run:'Check run'}

export function Command({text}:{text:string}) {
  const [message,set] = useState('')
  async function copy() {
    try { await navigator.clipboard.writeText(text); set('Copied') }
    catch { set('Select the command and copy manually.') }
  }
  return <div className="command"><code>{text}</code>
    <button onClick={copy}>Copy command</button><span role="status">{message}</span></div>
}

export function Queue({items,preview,count}:{items?:Inbox['items'],preview:boolean,count?:number}) {
  return <section><h2>Needs you <small>{count}</small></h2>
    {!items && <p>Inbox not available. Refresh to retry.</p>}
    {items?.length === 0 && <p>No decisions are waiting.</p>}
    {items?.map((item,index) => <details key={item.project + item.task + index}>
      <summary><b className={item.kind === 'blocker' ? 'red' : 'yellow'}>
        {item.kind === 'blocker' ? '■' : '▲'} {actions[item.kind]}</b> · <code>{item.project}</code>
        <span>{item.reason}</span></summary>
      <p>{item.task} · {item.record ?? 'Record not available'}</p>
      <a href={'#/projects/' + item.project + '/workflows'}>Inspect work →</a>
      {!preview && item.kind === 'approve_change' && item.run && <Decision key={item.run} project={item.project} run={item.run}/>}
      {!preview && item.command && !item.command.includes('…') && <Command text={item.command}/>}
    </details>)}
  </section>
}

// What the General Manager proposes (RC-017, proposed): ranked, with the fact the core found, the reason of its model, the
// evidence and the command the core prepared. Every command is text to copy, dismissing included: the page starts nothing.
export function Proposals({data,project}:{data?:ProposalsData,project?:string}) {
  const listed = data?.proposals?.filter(proposal => !project || proposal.project === project)
  const last = data?.last_run
  return <section><h2>General Manager <small>{listed?.length}</small></h2>
    {!data && <p>Proposals not available. Refresh to retry.</p>}
    {data && <p>{last ? 'Last run ' + last.run + ' at ' + last.created + ' · ' + last.outcome : 'The General Manager has not run yet.'}</p>}
    {listed?.length === 0 && <p>No open proposal.</p>}
    {listed?.map((proposal,index) => <details key={proposal.id ?? index}>
      <summary><b>{proposal.rank ?? '–'}</b> · <code>{proposal.project ?? 'portfolio'}</code> · {proposal.kind ?? 'kind not available'} ·
        since {proposal.since ?? 'not available'}<span>{proposal.fact ?? 'Fact not available'}</span></summary>
      <p>{proposal.reason ?? 'Reason not available'}</p>
      <p>Evidence · {proposal.evidence?.length ? proposal.evidence.map(item => <code key={item.ref}>{item.ref} </code>) : 'none'}</p>
      {proposal.command && <Command text={proposal.command}/>}
      {proposal.id && <Command text={'factory gm dismiss ' + proposal.id}/>}
    </details>)}
  </section>
}

export function Lines({picture,screen}:{picture:Picture,screen:string}) {
  const overview = picture.overview?.data
  const rows = picture.portfolio?.projects ?? overview?.projects
  if (!rows) return <p>Projects not available. Try refreshing.</p>
  if (!rows.length) return <p>No projects to show. Register a project to see its work here.</p>
  return <section><h2>{screen === 'mission' ? 'Project lines' : 'Projects'}
    <small>{picture.portfolio?.totals.projects ?? overview?.totals?.projects}</small></h2>
    {rows.map(row => {
      const id = row.project.id
      const light = row.light
      const tone = light && 'status' in light ? light.status : light?.colour ?? 'grey'
      const entry = overview?.projects?.find(item => item.project.id === id)
      return <article key={id}>
        <div className="row"><a href={'#/projects/' + id}>{id} ↗</a>
          <strong className={tone}>{lights[tone]}</strong></div>
        <p>{light?.text ?? 'Reason not available'}</p>
        <div className="rail"><span>{row.runs.open} open</span><i/><span>{row.runs.merged} merged</span></div>
        {'setup' in row && screen === 'projects' && <p>
          Setup · {row.setup.init?.result ?? 'not available'}<br/>
          Environment · {row.setup.doctor?.result ?? 'not available'}<br/>
          Session · {row.session.open ? 'Open until ' + row.session.valid_until : 'Closed'}
        </p>}
        {screen === 'costs' && <p>Estimated cost (USD) · {entry?.estimated_cost_usd ?? 'not available'}</p>}
        {screen === 'evidence' && <p>Checks passed · {entry?.summary?.evidence.passed ?? 'not available'} ·
          Failed · {entry?.summary?.evidence.failed ?? 'not available'}</p>}
        <details><summary>Inspect source</summary><pre>{JSON.stringify(row,null,2)}</pre></details>
      </article>
    })}
  </section>
}

export function Activity({picture}:{picture:Picture}) {
  const events = picture.portfolio?.activity.events ?? picture.overview?.data.activity?.events
  return <section><h2>Recent activity</h2>
    {!events && <p>Activity not available</p>}
    {events?.length === 0 && <p>No events recorded yet.</p>}
    {events?.slice().sort((a,b) => b.at.localeCompare(a.at)).map(event => <article key={event.project + event.record}>
      <code>{event.project} · {event.at}</code><p>{event.text}</p></article>)}
  </section>
}
