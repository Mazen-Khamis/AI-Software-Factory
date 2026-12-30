// What a link of a chain holds, beside its records: the text of the intent, the statement, the goal, the change, the tests, the
// findings. Each part comes from the resource that has it; one that no resource has is planned, with its reason.
import type {ReactNode} from 'react'
import type {Link} from '../generated/lifecycle'
import {Availability} from './Availability'
import {readOnly,useResource} from './data'
import {draftPath} from './drafts'
import type {Place,Task} from './Engineering'
import {Findings} from './Plans'
import {Resource,Value,ready} from './shared'

type Props = {link:Link, row:Task, place:Place}
const CONTENT:Partial<Record<Link['id'],(props:Props) => ReactNode>> = {intent:IntentText, requirement:Statement, plan:Goal, code:Change, tests:Tests, results:SingleTests, review:Reviews}

export function LinkContent(props:Props) {
  const Content = CONTENT[props.link.id]
  return Content && props.link.current.length ? <div className="content"><Content {...props}/></div> : null
}

const pathOf = ({project}:Place) => 'projects/' + encodeURIComponent(project)
const useChain = (row:Task, place:Place) => useResource('chain', row.requirement ? pathOf(place) + '/chains/' + encodeURIComponent(row.requirement) + place.query : undefined)

// The draft that brought the task; the public view holds none.
function useDraft(row:Task, place:Place) {
  const intent = row.links.find(one => one.id === 'intent')?.current[0]?.id
  return useResource('draft', intent && !readOnly ? draftPath(place.project,intent) + place.query : undefined)
}

function IntentText({row,place}:Props) {
  const draft = useDraft(row,place)
  if (readOnly) return null
  return <Resource of={draft} title="The text of the intent">{({intent,questions}) => <><blockquote>{intent}</blockquote>
    {questions.length > 0 && <details><summary>Questions of the drafter · {questions.length}</summary>
      <ol>{questions.map(one => <li key={one.number}>{one.text}<br/><span className="dim">{one.answer ?? 'no answer recorded'}</span></li>)}</ol></details>}</>}</Resource>
}

function Statement({row,place}:Props) {
  const found = ready(useResource('project', pathOf(place) + place.query))?.requirements?.find(one => one.id === row.requirement)
  return <blockquote>{found?.statement ?? <span className="dim">statement not available</span>}</blockquote>
}

const usePlan = (row:Task, place:Place) => ready(useResource('plans', pathOf(place) + '/plans' + place.query))?.plans.find(one => one.plan === row.plan)

function Goal({row,place}:Props) {
  const plan = usePlan(row,place), task = plan?.tasks.find(one => one.id === row.id)
  if (!plan) return null
  return <><blockquote>{plan.goal}</blockquote>{task && <p className="dim">This task · {task.purpose} · attempts {task.attempts} of {plan.attempts_max}</p>}</>
}

// The change itself. No resource delivers its lines, so the page names the two commits and where they can be compared.
function Change({link,row,place}:Props) {
  const chain = ready(useChain(row,place)), run = link.current[0]
  const base = chain?.tasks.flatMap(task => task.runs).find(one => one.run === run.id)?.base_commit, repository = chain?.project.repository
  if (readOnly) return null
  return <><p><Availability state="planned" text="the diff of the change · no resource delivers it yet"/></p>
    {base && run.commit && <p className="dim">Until then · <code>git diff {base.slice(0,7)}...{run.commit.slice(0,7)}</code> in the project
      {repository && <> · <a href={`https://github.com/${repository}/compare/${base}...${run.commit}`} target="_blank" rel="noreferrer">compare on GitHub ↗</a></>}</p>}</>
}

function Tests({row,place}:Props) {
  const chain = useChain(row,place), draft = ready(useDraft(row,place))
  const names = ready(chain)?.tasks.find(task => task.id === row.id)?.tests
  return <>{names ? <ul className="files">{[...names.acceptance_tests,...names.test_support].map(path => <li key={path}><Value of={path}/></li>)}</ul> :
    <p className="dim">{chain.state === 'loading' ? 'Loading the names of the files…' : 'The names of the files are not available.'}</p>}
    {draft?.content?.tests.map(file => <details key={file.path}><summary>{file.path} · as in the draft {draft.task}</summary><pre>{file.text}</pre></details>)}</>
}

function SingleTests() {
  return <Availability state="planned" text="the result of each single test · the evidence holds one result for the whole change"/>
}

function Reviews({link,row,place}:Props) {
  const runs = usePlan(row,place)?.tasks.find(one => one.id === row.id)?.runs.filter(one => link.current.some(entry => entry.run === one.run))
  return runs?.length ? <Findings attempts={runs}/> : null
}
