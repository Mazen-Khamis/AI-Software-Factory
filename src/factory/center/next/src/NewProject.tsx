// A new project (FR-200, SR-058): its three values, and the dialog of the action "project-create". `inputs` come from the address, where a
// prepared action put them. The core creates nothing from this page: its answer is the command for the terminal, and that is the normal way.
import {useId,useState} from 'react'
import type {Envelope} from '../generated/envelope'
import {CREATE_STEPS,LONGEST,PROJECT_NAME} from './actions'
import {Act} from './Act'
import {Availability} from './Availability'
import {Card} from './Card'
import {answered,useResource} from './data'
import {originOf,useExpiry} from './Prepared'
import {link,type Inputs} from './route'
import {Answer,Badge,Command,Facts,Resource,Said,ready} from './shared'

const LEVELS = [['open','A public repository on GitHub: everybody can read it, with this description. Roles and managers may work on it.'],
  ['restricted','A private repository on GitHub. Only its name, its state and its counts may go to a model.']]
const SEEN:Record<string,string> = {open:'everybody: the repository and this description are public', restricted:'only who has access to the private repository'}
// The conditions the core names when it leaves the creation to the terminal (contract.md): no failure.
const LEFT_TO_THE_TERMINAL = ['project_not_open','not_in_configuration','no_session','frame_needs_human_key']

export function NewProject({inputs = {}, query}:{inputs?:Inputs, query:string}) {
  const {prepared,...values} = inputs
  const [given,edit] = useState({name:'', confidentiality:'open', description:'', ...values})
  const [answer,hold] = useState<Envelope>()
  const rule = useId(), local = useId()
  const loaded = useResource('conversation', prepared ? 'manager' + query : undefined)
  const origin = ready(loaded)?.prepared.find(one => one.id === prepared)
  useExpiry(origin?.state === 'open' ? [origin] : [])
  const change = (key:keyof typeof given) => (event:{target:{value:string}}) => { hold(undefined); edit({...given, [key]:event.target.value}) }
  const name = given.name.trim(), description = given.description.trim(), {confidentiality} = given
  const fits = new RegExp('^(?:' + PROJECT_NAME + ')$').test(name)
  const missing = !name || !description ? 'a name and a description are missing' : !fits ? 'the name does not follow its rule' :
    !Object.hasOwn(SEEN,confidentiality) ? 'the factory creates no project of this level' : undefined
  const over = !prepared || origin?.state === 'open' ? undefined : loaded.state === 'loading' ? 'the prepared action is being read' :
    origin ? 'the prepared action is over: ' + (origin.why ?? origin.state) : 'the prepared action was not found'
  return <><Card title="New project">
    {prepared && <article><h3>Prepared by the General Manager, a model</h3><Resource of={loaded} title="Prepared action">{() =>
      origin?.state === 'open' ? <><Facts rows={originOf(origin)}/><p>Nothing was created. Read the values below and correct them.</p></> :
        <p><Availability state="unavailable" text={over}/> <a href={link({screen:'new-project', query})}>Start with an empty form</a></p>}</Resource></article>}
    <article className="form">
      <label>Name<input value={given.name} maxLength={100} aria-describedby={rule} aria-invalid={!!name && !fits} onChange={change('name')}/></label>
      <p id={rule} className={name && !fits ? 'attention' : 'dim'}>{name && !fits && '▲ '}Small letters, digits and hyphens, at most 100, no hyphen first. No name Windows keeps for itself, such as con.</p>
      <fieldset><legend>Confidentiality</legend>{LEVELS.map(([level,means]) => <label key={level}><input type="radio" name="confidentiality" value={level} checked={confidentiality === level}
        onChange={change('confidentiality')}/><span><b>{level}</b><br/><span className="dim">{means}</span></span></label>)}
        <label><input type="radio" name="confidentiality" value="local" checked={confidentiality === 'local'} disabled aria-describedby={local}/><span><b>local</b><br/>
          <span id={local}><Availability state="restricted" text="another rule than SR-040: the factory does not work on a project that stays on one machine"/></span></span></label></fieldset>
      <label>Description<textarea value={given.description} maxLength={LONGEST.description} onChange={change('description')}/></label>
      <p className="dim">{given.description.length} of {LONGEST.description} characters · It becomes the README, as one paragraph.</p>
      {confidentiality === 'open' && <p className="attention">▲ An open project is public: everybody can read its repository and this description.</p>}
      <Act op="project-create" ids={{name, confidentiality}} text={description} blocked={over ?? missing} onAnswer={hold} answer={envelope => <Created of={envelope} name={name}/>}
        facts={[['Name',name], ['Confidentiality',confidentiality], ['Who can read it',SEEN[confidentiality]], ...(origin ? [['Prepared by','the General Manager, a model'] as [string,string], ...originOf(origin)] : [])]}/>
      <p className="dim">The command center checks the values and gives you the command. You run it in your terminal, because the first commit of a project is signed with the human key.</p>
    </article></Card>
    {answer && <Card title={LEFT_TO_THE_TERMINAL.includes(answer.error?.code ?? '') ? 'In the terminal' : 'Answer of the core'}><article><Created of={answer} name={name}/></article></Card>}
  </>
}

// What the core answered: the command to type, the steps that were done, or the step that failed; anything else as every answer.
function Created({of,name}:{of:Envelope, name:string}) {
  const {error,next} = of, typed = next && 'command' in next && <p><Command text={next.command} powershell={next.powershell}/></p>
  if (error && LEFT_TO_THE_TERMINAL.includes(error.code)) return <div role="status">
    <p><strong>Run this in your terminal.</strong> Nothing was created yet.</p>
    {typed}
    <p className="dim">Why not here: <Said text={error.text}/>.</p>
    <p>The command shows what it will do and asks you first. Then it takes five steps:</p><Steps/>
    <p>After the last step the project is in the workspace. Then sign its policy, before the first intent and before <code>factory serve --session</code>: the command says how at its end.</p></div>
  if (error?.code === 'project_step_failed') return <div role="alert">
    <p><Badge tone="failed">■ A step did not finish</Badge></p><p><Said text={error.text}/>.</p>
    <Steps failed={/^the step (\w+) /.exec(error.text)?.[1]}/>
    <p>Run it again:</p>{typed}</div>
  if (!answered(of)) return <Answer envelope={of}/>
  const {steps = [],exists = [],waiting = []} = of.data as Partial<Made>
  return <div role="status"><p><Badge tone="done">● Created</Badge> <a href={link({screen:'project', project:name})}>Open the project →</a></p>
    <ol>{steps.map(one => <li key={one.step}>{one.title} · {one.state}</li>)}</ol>
    <h3>What exists</h3><ul>{exists.map(one => <li key={one}>{one}</li>)}</ul>
    {waiting.length > 0 && <><h3>What waits</h3><ul>{waiting.map(one => <li key={one.step}>▲ {one.step} · {one.why}</li>)}</ul></>}</div>
}
type Made = {steps:{step:string, title:string, state:string}[], exists:string[], waiting:{step:string, why:string}[]}

const Steps = ({failed}:{failed?:string}) => <ol>{Object.entries(CREATE_STEPS).map(([step,title]) =>
  <li key={step}>{title}{step === failed && <> <strong className="failed">■ did not finish</strong></>}</li>)}</ol>
