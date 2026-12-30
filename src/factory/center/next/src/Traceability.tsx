// From each requirement to its tasks, their tests and what the verification said of them (FR-120, FR-161): one row per task. The
// states are those of the chain; a requirement that no task names stands here with its gap.
import type {Chain} from '../generated/chain'
import type {Lifecycle,Link} from '../generated/lifecycle'
import type {Project} from '../generated/project'
import {Card} from './Card'
import {readOnly,useResource} from './data'
import {LinkState,NoProject,Records} from './Engineering'
import {link} from './route'
import {Badge,Resource,Status,Value,ready} from './shared'

type Requirement = NonNullable<Project['requirements']>[number]
type Row = Lifecycle['tasks'][number]
const COLUMNS = ['Task','Tests','States approved','Result of the verification']

export function Traceability({project,query}:{project?:string, query:string}) {
  const path = project && 'projects/' + encodeURIComponent(project)
  const loaded = useResource('project', path && path + query), chains = useResource('lifecycle', path && path + '/lifecycle' + query)
  if (!project) return <NoProject title="Traceability"/>
  return <Card title={'From requirement to test · ' + project}>
    <Resource of={loaded} title="Requirements">{data => <Resource of={chains} title={'Chains of ' + project}>{({tasks}) => <>
      <p className="dim">A result belongs to a whole change: the evidence says whether all tests of the task passed, not which one.</p>
      {data.requirements?.map(one => <Requirement key={one.id} of={one} rows={tasks.filter(task => task.requirement === one.id)} project={project} query={query}/>)}
      {!data.requirements?.length && <p className="dim">No requirement yet. It appears here once it is on the default branch.</p>}
    </>}</Resource>}</Resource>
  </Card>
}

function Requirement({of,rows,project,query}:{of:Requirement, rows:Row[], project:string, query:string}) {
  const chain = ready(useResource('chain', 'projects/' + encodeURIComponent(project) + '/chains/' + encodeURIComponent(of.id) + query))
  return <article><h3><code>{of.id}</code> · {of.statement}</h3>
    {!rows.length && <p><Badge tone="attention">▲ No task</Badge> No task names this requirement, so no test covers it.</p>}
    {rows.length > 0 && <table><thead><tr>{COLUMNS.map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{rows.map(row => <TaskRow key={row.id} row={row} tests={chain?.tasks.find(task => task.id === row.id)?.tests} place={{project,query}}/>)}</tbody></table>}
  </article>
}

type TaskProps = {row:Row, tests?:Chain['tasks'][number]['tests'], place:{project:string, query:string}}

function TaskRow({row,tests,place}:TaskProps) {
  const of = (id:Link['id']) => row.links.find(one => one.id === id), files = of('tests')?.current[0]?.files
  return <tr>
    <th scope="row"><a href={link({screen:'engineering', task:row.id, ...place})}>{row.id}</a><br/>{row.status && <Status of={row.status}/>}</th>
    <td>{tests ? <ul className="files">{tests.acceptance_tests.map(path => <li key={path}><Value of={path}/></li>)}</ul> :
      <span className="dim">{files === undefined ? 'no tests yet' : files + ' file(s) · names not available'}</span>}</td>
    <td><State of={of('tests')}/></td>
    <td><State of={of('results')}/>{of('results') && <Records of={of('results')!.current} link="results" place={{...place, task:row.id}}/>}</td>
  </tr>
}

function State({of}:{of?:Link}) {
  if (!of || of.state === 'planned') return <span className="dim">not available</span>
  return <><LinkState of={of.state}/>{of.reason && !readOnly && <p className="dim">{of.reason}</p>}</>
}
