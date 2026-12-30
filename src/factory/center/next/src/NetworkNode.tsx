// What the chosen node of the network holds (FR-202), beside the drawing: its text, its files, its results or its findings as the core
// reads them from the file, the record or the commits (resource `network-node`). Every text is shown as text; an identifier leads to
// its node. The public view holds the network alone: there nothing is asked for, and only what the network says is shown.
import {useMemo,type ReactNode} from 'react'
import type {NetworkNode} from '../generated/network-node'
import {PartValue,stateOf as availabilityOf,useShowPlanned,type Part} from './Availability'
import {readOnly,useResource} from './data'
import {NodeLink,State,wordsOf,type Place} from './Network'
import {KINDS,type Graph,type Kind,type Node} from './network'
import {link} from './route'
import {SignerMark} from './Signer'
import {Badge,Facts,Resource,Status,Value,short,usd,when} from './shared'

type Content = NetworkNode['content']
type Of<K extends Kind> = Extract<Content,{kind:K}>
type Props<K extends Kind> = {of:Of<K>, parts:Record<string,Part>, to:Lead}
type Lead = (kind:Kind, ref:string|null|undefined) => ReactNode      // an identifier, as a link where the network has its node
type Row = [string,ReactNode]

export function Inspector({node,graph,place}:{node:Node, graph:Graph, place:Place}) {
  const path = 'projects/' + encodeURIComponent(place.project) + '/network/' + encodeURIComponent(node.id) + place.query
  const loaded = useResource('network-node', readOnly ? undefined : path)
  const nodes = useMemo(() => new Map(graph.nodes.map(one => [one.kind + ' ' + one.ref,one])),[graph.nodes])
  const to:Lead = (kind,ref) => { const found = nodes.get(kind + ' ' + ref); return found ? <NodeLink of={found} place={place}/> : <Value of={ref ?? null} format={short}/> }
  const view = (name:string) => link({screen:'network', project:place.project, query:place.query, node:node.id, view:name})
  return <>
    <h3>{KINDS[node.kind]} · <Value of={node.ref} format={short}/></h3>
    <p>{node.title}</p>
    <p><State of={node}/>{node.earlier && <> <Badge tone="dim">○ Earlier</Badge> its task has moved on since</>}</p>
    <p className="ways"><a href={view('focus')}>Focus</a> <a href={view('impact')}>Impact</a>
      {node.tasks.map(task => <a key={task} href={link({screen:'engineering', project:place.project, task, query:place.query})}>Chain of {task}</a>)}</p>
    {readOnly ? <p className="dim">What it holds is not part of the public view.</p> :
      <Resource of={loaded} title="What it holds">{({content,parts,cut}) => <Holds {...{content,parts,cut,to}}/>}</Resource>}
    <Links node={node} graph={graph} place={place}/>
    <p className="dim">Source · {node.source.type} <Value of={node.source.ref} format={short}/>{node.at && <> · {when(node.at)}</>}</p>
  </>
}

function Links({node,graph,place}:{node:Node, graph:Graph, place:Place}) {
  const nodes = new Map(graph.nodes.map(one => [one.id,one]))
  const list = (name:string, end:'from'|'to', edges:Graph['edges']) => edges.length > 0 && <><h4>{name}</h4><ul className="files">{edges.map((edge,index) =>
    <li key={index}><span className="dim">{wordsOf(edge)}</span> <NodeLink of={nodes.get(edge[end])!} place={place}/></li>)}</ul></>
  return <>{list('Follows from','from',graph.edges.filter(edge => edge.to === node.id))}{list('Leads to','to',graph.edges.filter(edge => edge.from === node.id))}</>
}

const READERS:{[K in Kind]:(props:Props<K>) => ReactNode} = {requirement:Requirement, task:Task, plan:Plan, change:Change, file:File, test:Test, run:Run,
  evidence:Evidence, review:Review, decision:Decision, merge:Merge}

function Holds({content,parts,cut,to}:Pick<NetworkNode,'content'|'parts'|'cut'> & {to:Lead}) {
  const Reader = READERS[content.kind] as (props:{of:Content, parts:Record<string,Part>, to:Lead}) => ReactNode, left = Object.entries(cut)
  return <>{left.length > 0 && <p className="attention">▲ Too long to be shown whole. Left out: {left.map(([name,count]) => name.replaceAll('_',' ') + ' ' + count).join(', ')} (characters of a text, rows of a list).</p>}
    <Reader of={content} parts={parts} to={to}/></>
}

// ---------------------------------------------------------------- the parts of a content

const FOLDED = 500                                           // characters of a text that stand open

function Text({of,code}:{of:string, code?:boolean}) {
  const whole = code ? <pre>{of}</pre> : <blockquote>{of}</blockquote>
  return of.length <= FOLDED ? whole : <details><summary>{of.length} characters · {of.slice(0,80).trimEnd()}…</summary>{whole}</details>
}

// A part with its heading and its state: what is only planned leaves with "Show planned".
function Section({title,of,children}:{title:string, of?:Part, children?:ReactNode}) {
  const planned = useShowPlanned()
  if (of && availabilityOf(of) === 'planned' && !planned) return null
  return <><h4>{title}</h4>{of ? <PartValue of={of}>{children}</PartValue> : children}</>
}

// Only an address of GitHub is one to follow; anything else the core named is not.
function OnGitHub({url,children}:{url:string|null, children:ReactNode}) {
  return url?.startsWith('https://github.com/') ? <a href={url} target="_blank" rel="noreferrer">{children} ↗</a> : null
}

const listed = (items:ReactNode[]) => items.length ? <ul className="files">{items.map((item,index) => <li key={index}>{item}</li>)}</ul> : <Value of={null}/>
const inRow = (items:ReactNode[]) => items.length ? items.map((item,index) => <span key={index}>{index > 0 && ', '}{item}</span>) : <Value of={null}/>
const time = (of:string|null) => <Value of={of} format={when}/>
const file = (path:string, url:string|null):Row => ['File', <><Value of={path}/> <OnGitHub url={url}>on GitHub</OnGitHub></>]
const amounts = (of:Record<string,unknown>|null) => <Value of={of && Object.entries(of).map(([name,value]) => name.replaceAll('_',' ') + ' ' + value).join(' · ')}/>

type Approval = Of<'requirement'>['approval']
const approvedBy = (of:Approval, part:Part):Row => ['Approval', <><Status of={of.state}/> <PartValue of={part}><SignerMark of={of.signed_by ?? undefined}/> <Value of={of.record}/> · {time(of.at)}</PartValue></>]

function Requirement({of,parts}:Props<'requirement'>) {
  return <><Section title="Statement" of={parts.text}><Text of={of.statement}/></Section>
    <h4>Acceptance criteria</h4><ol>{of.acceptance_criteria.map((text,index) => <li key={index}>{text}</li>)}</ol>
    <Facts rows={[approvedBy(of.approval,parts.approval), file(of.path,of.url)]}/></>
}

function Task({of,parts,to}:Props<'task'>) {
  return <><Section title="Instruction" of={parts.text}><Text of={of.instruction}/></Section>
    <Facts rows={[['Requirement', to('requirement',of.requirement)], approvedBy(of.approval,parts.approval),
      ['Tests', listed(of.acceptance_tests.map(path => to('test',path)))], ['Test support', listed(of.test_support.map(path => <Value of={path}/>))],
      ['May change', listed(of.allowed_paths.map(path => <Value of={path}/>))], ['Limits', amounts(of.limits)], ['Model', <Value of={of.model}/>], file(of.path,of.url)]}/>
    <Section title="In the plan" of={parts.plan}>{of.plan && <><p>{to('plan',of.plan.id)} · {of.plan.goal}</p>
      <p className="dim">This task · {of.plan.purpose}{of.plan.after.length > 0 && <> · after {inRow(of.plan.after.map(task => to('task',task)))}</>}</p></>}</Section></>
}

const spent = (used:number|null, most:number|null) => used === null || most === null ? <Value of={undefined}/> : <Value of={usd(used) + ' of ' + usd(most) + ' USD'}/>

function Plan({of,parts,to}:Props<'plan'>) {
  return <><Section title="Goal" of={parts.text}><Text of={of.goal}/></Section>
    <h4>Tasks</h4>{listed(of.tasks.map(task => <>{to('task',task.id)} {task.status ? <Status of={task.status}/> : <Value of={undefined}/>}<br/>{task.purpose}
      {task.after.length > 0 && <span className="dim"> · after {inRow(task.after.map(one => to('task',one)))}</span>}</>))}
    <Facts rows={[approvedBy(of.approval,parts.approval), ['Intent', <Value of={of.intent}/>], ['Attempts', <Value of={'at most ' + of.attempts_max + ' per task'}/>],
      ['Time', <Value of={of.used.minutes + ' of ' + of.budget.minutes + ' minutes'}/>], ['Estimated cost', spent(of.used.cost_usd,of.budget.cost_usd)], ['Budget basis', of.budget.basis],
      ['Runs', <Value of={of.used.runs + ' · open ' + of.used.open_runs + ' · role runs ' + of.used.role_runs}/>], file(of.path,of.url)]}/>
    <Section title="Team" of={parts.team}>{listed(of.team.map(one => <><b>{one.role}</b>{one.specialisation && ' · ' + one.specialisation}<br/><span className="dim">{one.reason}</span></>))}</Section></>
}

const lines = (sign:string, of:number|null) => of === null ? <span className="dim">not counted</span> : sign + of

function Change({of,parts,to}:Props<'change'>) {
  return <><Section title="Commits" of={parts.commits}>{listed(of.commits.map(one => <>{one.subject}<br/><span className="dim"><Value of={one.commit} format={short}/> · {when(one.at)}</span> <OnGitHub url={one.url}>commit</OnGitHub></>))}</Section>
    <Section title="Changed files" of={parts.files}><table><thead><tr>{['File','Lines added','Lines deleted'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{of.files.map(one => <tr key={one.path}><td>{to('file',one.path)}<br/><span className="dim">{one.status}</span></td><td className="number ok">{lines('+',one.added)}</td><td className="number blocked">{lines('−',one.deleted)}</td></tr>)}</tbody></table></Section>
    <Section title="Diff" of={parts.diff}><OnGitHub url={of.diff_url}>Open the diff on GitHub</OnGitHub></Section>
    <Section title="The lines here" of={parts.diff_text}/>
    <Facts rows={[['Task', to('task',of.task)], ['Run', to('run',of.run)], ['Merge', to('merge',of.merge_commit)], ['Commit', <Value of={of.commit} format={short}/>], ['Starts from', <Value of={of.base_commit} format={short}/>]]}/></>
}

function File({of,parts,to}:Props<'file'>) {
  return <><Facts rows={[file(of.path,of.url), ['On the default branch', of.on_default_branch ? 'yes' : 'no']]}/>
    <Section title="Changed by" of={parts.changes}>{listed(of.changes.map(one => <>{to('change',one.commit)} · {to('task',one.task)} · {to('run',one.run)}<br/><span className="dim">{when(one.at)}</span> <OnGitHub url={one.url}>commit</OnGitHub></>))}</Section>
    <Section title="Names in the file" of={parts.code_graph}>{listed(of.symbols.map(one => <><code>{one.label}</code> <span className="dim">{one.kind}</span></>))}</Section></>
}

function Test({of,parts,to}:Props<'test'>) {
  return <><Section title="Results" of={parts.results}>{listed(of.results.map(one => <><Status of={one.result}/> {to('evidence',one.evidence)} · {to('run',one.run)}<br/><span className="dim">{when(one.at)}
      {!one.of_current_tests && ' · of an earlier state of the tests'}</span></>))}</Section>
    <Section title="Text" of={parts.text}><Text of={of.text} code/></Section>
    <Section title="Result of each single test" of={parts.single_results}/>
    <Facts rows={[['Tasks', inRow(of.tasks.map(task => to('task',task)))], file(of.path,of.url)]}/></>
}

function Run({of,parts,to}:Props<'run'>) {
  return <><Section title="Instruction" of={parts.order}><Text of={of.instruction}/></Section>
    <Section title="What stopped it" of={parts.blockers}>{listed(of.blockers.map(one => <><Badge tone="blocked">■ {one.code}</Badge> {one.text}<br/><span className="dim"><Value of={one.record}/> · {one.decision ? 'decided: ' + one.decision : 'not decided yet'}</span></>))}</Section>
    <Section title="Evidence" of={parts.evidence}>{listed(of.evidence.map(one => to('evidence',one)))}</Section>
    <Section title="Record of the run" of={parts.record}><Facts rows={[['Outcome', <Status of={of.outcome}/>], ['Started', time(of.started)], ['Ended', time(of.ended)], ['Seconds', <Value of={of.duration_seconds}/>],
      ['Model', <Value of={of.model_reported}/>], ['Agent', <Value of={of.agent && of.agent.name + ' ' + of.agent.version}/>], ['Tokens', amounts(of.tokens)],
      ['Estimated USD', <Value of={of.estimated_cost_usd} format={usd}/>], ['Reason', of.reason?.text || <Value of={of.reason && of.reason.code}/>]]}/></Section>
    <Facts rows={[['Task', to('task',of.task)], ['Change', to('change',of.commit)], ['Attempt', <Value of={of.attempt}/>], ['Follows', to('run',of.after)], ['Because of', to('review',of.follows_review)],
      ['Ordered', time(of.ordered)], ['Work order', <Value of={of.work_order}/>], ['Model asked for', <Value of={of.model_requested}/>], ['Adapter', <Value of={of.adapter}/>], ['Limits', amounts(of.limits)],
      ['Starts from', <Value of={of.base_commit} format={short}/>]]}/>
    <p><OnGitHub url={of.job_url}>Job on GitHub</OnGitHub></p></>
}

function Evidence({of,parts,to}:Props<'evidence'>) {
  return <><p>Verified {when(of.at)}</p>
    <Section title="Tests" of={parts.tests}>{amounts(of.tests)}{of.failed_tests.length > 0 && <><p>Failed:</p>{listed(of.failed_tests.map(name => <code>{name}</code>))}</>}</Section>
    <Section title="Record" of={parts.record}><Facts rows={[['Run', to('run',of.run)], ['Task', to('task',of.task)], ['Change', to('change',of.commit)], ['Starts from', <Value of={of.base_commit} format={short}/>],
      ['Pull request', <Value of={of.pull_request}/>], ['Attestation', of.attested ? 'verified' : 'not verified'], ['State of the tests', <Value of={of.test_state} format={short}/>],
      ['Definition', <Value of={of.definition}/>], ['Environment', amounts(of.environment)]]}/></Section>
    <p><OnGitHub url={of.verification_url}>Verification on GitHub</OnGitHub></p></>
}

const SEVERITIES = {blocking:['■ blocking','blocked'], should:['▲ should','attention'], note:['◇ note','dim']}

function Review({of,parts,to}:Props<'review'>) {
  return <><p>By the {of.role} · {when(of.at)}</p>
    <Section title="Findings" of={parts.findings}>{listed(of.findings.map(one => <><Badge tone={SEVERITIES[one.severity][1]}>{SEVERITIES[one.severity][0]}</Badge> {to('file',one.path)}<br/>{one.text}</>))}</Section>
    <Section title="Run of the role" of={parts.role_run}><Value of={of.role_run}/> · <Value of={of.model}/></Section>
    <Facts rows={[['Evidence it read', to('evidence',of.evidence)], ['Run', to('run',of.run)], ['Change', to('change',of.commit)], ['Task', to('task',of.task)]]}/></>
}

function Decision({of,parts,to}:Props<'decision'>) {
  return <><Section title="Decision" of={parts.record}><p><SignerMark of={of.grade === 1 ? 'plan' : of.signed_by}/> {when(of.at)}</p></Section>
    {of.reason && <><h4>Reason</h4><Text of={of.reason}/></>}
    <Section title="Criteria of the plan" of={parts.criteria}>{listed(of.criteria.map(one => <><code>{one.id}</code> {one.text}</>))}</Section>
    <Facts rows={[['Task', to('task',of.task)], ['Change', to('change',of.commit)], ['Evidence', to('evidence',of.evidence)], ['Record', <Value of={of.record}/>]]}/></>
}

function Merge({of,parts,to}:Props<'merge'>) {
  return <><Section title="Commit" of={parts.commit}><p>{of.subject}<br/><span className="dim">{time(of.at)}</span></p></Section>
    <Section title="Pull request" of={parts.pull_request}><Value of={'#' + of.pull_request}/></Section>
    <Facts rows={[['Changes', inRow(of.changes.map(one => to('change',one)))], ['Runs', inRow(of.runs.map(one => to('run',one)))], ['Tasks', inRow(of.tasks.map(one => to('task',one)))]]}/>
    <p><OnGitHub url={of.url}>Merge commit on GitHub</OnGitHub></p></>
}
