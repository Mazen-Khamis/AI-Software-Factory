// The agents of the factory (FR-203, ADR-0026): the list by stage, and a page per agent. The registry describes and changes nothing:
// a change is a draft change of the factory that the owner merges.
import type {ReactNode} from 'react'
import type {AgentRegistry} from '../generated/agent-registry'
import {Availability,PartNotes,PartValue,stateOf,useShowPlanned,type Part} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {link} from './route'
import {Badge,Command,Facts,Resource,Said,Value,usd} from './shared'

type Agent = AgentRegistry['agents'][number]
const STAGES:Record<Agent['stage'],string> = {drafting:'Drafting', implementing:'Implementing', reviewing:'Reviewing', ci:'Checks in CI', portfolio:'Managers and assistant'}

export function Registry({agent,query}:{agent?:string, query:string}) {
  const loaded = useResource('agent-registry', 'agent-registry' + query)
  return <Resource of={loaded} title="Agent Registry">{data => {
    if (!agent) return <Listed {...data} query={query}/>
    const found = data.agents.find(one => one.key === agent)
    return <><p><a href={link({screen:'registry', query})}>← All agents</a></p>
      {found ? <One of={found} {...{data,query}}/> : <p>The registry holds no agent <code>{agent}</code>.</p>}</>
  }}</Resource>
}

function Listed({agents,parts,query}:AgentRegistry & {query:string}) {
  const planned = useShowPlanned(), shown = agents.filter(agent => agent.built || planned)
  return <Card title="Agents of the factory" count={shown.length}>
    <PartNotes of={[['Agents',parts.agents],['Use',parts.use],['Revision',parts.revision],['Skills',parts.skills]]}/>
    {shown.length > 0 && <table className="agents"><thead><tr>{['Agent','State','For','Model'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      {(Object.keys(STAGES) as Agent['stage'][]).filter(stage => shown.some(agent => agent.stage === stage)).map(stage => <tbody key={stage}>
        <tr><th colSpan={4} scope="rowgroup">{STAGES[stage]}</th></tr>
        {shown.filter(agent => agent.stage === stage).map(agent => <tr key={agent.key}>
          <td><a href={link({screen:'registry', agent:agent.key, query})}>{agent.name}</a></td><td><Built of={agent}/></td><td>{agent.purpose}</td>
          <td>{agent.built && (agent.model.name || agent.model.source ? <Value of={agent.model.name ?? agent.model.source}/> : <PartValue of={agent.parts.model}/>)}</td></tr>)}
      </tbody>)}</table>}
    <p><a href={link({screen:'agents', query})}>What ran in each project →</a></p>
  </Card>
}

const Built = ({of}:{of:Agent}) => of.built ? <Badge tone="ok">● Built</Badge> : <Availability state="planned"/>

function One({of,data,query}:{of:Agent, data:AgentRegistry, query:string}) {
  const planned = useShowPlanned(), {parts,model,source} = of
  if (!of.built && !planned) return <p>{of.name} is not built yet. “Show planned” shows what it is for.</p>
  const held = (rows:[name:string, part:Part, value:ReactNode][]) => rows.filter(([,part]) => planned || stateOf(part) !== 'planned')
    .map(([name,part,value]):[string,ReactNode] => [name, <PartValue of={part}>{value}</PartValue>])
  return <>
    <div className="overview">
      <Card title={of.name}><article><p><Built of={of}/></p><p>{of.purpose}</p>
        <Facts rows={[['Stage',STAGES[of.stage]], ['Works when',<Said text={of.rule}/>], ['Reads',<Names of={of.reads}/>], ['Writes',<Names of={of.writes}/>], ['Never sees',<Names of={of.never_sees}/>]]}/></article></Card>
      <Card title="Model and tools"><article><Facts rows={held([
        ['Model', parts.model, <>{model.name && <Value of={model.name}/>}{model.name && model.source && ' · '}{model.source && <>named by {model.source}</>} </>],
        ['Provider', parts.provider, <Value of={of.provider}/>],
        ['Tools', parts.tools, <Names of={of.tools}/>],
        ['Skills', parts.skills, <Names of={of.skills.map(({name,version}) => name + ' ' + version)}/>]])}/></article></Card>
    </div>
    <Card title="Use per model"><Use of={of} whole={data.parts.use}/><p><a href={link({screen:'agents', query})}>What ran in each project →</a></p></Card>
    <Card title="Change this agent">
      <article><Availability state={stateOf(data.parts.change)} text={data.change.reason} action="Propose a change"/>
        <p>Takes effect · {data.change.takes_effect}</p></article>
      <article><h3>Where it is described</h3><Facts rows={[['Description',<Value of={source.description}/>], ['Instruction',source.instruction ? <Value of={source.instruction}/> : 'none: it has no instruction'],
        ['Revision',<PartValue of={data.parts.revision}><Value of={data.revision}/></PartValue>]]}/>
        {source.entry && <details><summary>The entry as it is now</summary><pre>{source.entry}</pre></details>}</article>
      <article><h3>Propose it in the terminal</h3><p>You type these steps yourself; this page runs none of them.</p>
        <ol className="steps">{of.steps.map(({text,command,powershell},index) => <li key={index}>{text && <p><Said text={text}/></p>}{command && <Command text={command} powershell={powershell}/>}</li>)}</ol></article>
    </Card>
  </>
}

const Names = ({of}:{of:string[]}) => of.length ? <ul className="names">{of.map(name => <li key={name}><Value of={name}/></li>)}</ul> : <span className="dim">nothing</span>

// Null is "not known", never zero; what a sum leaves out stands beside it.
const known = (value:number|null, format:(value:number) => string = String) => value === null ? <span className="dim">not known</span> : format(value)

function Use({of:{use,parts},whole}:{of:Agent, whole:Part}) {
  const planned = useShowPlanned()
  if (!use.length) return <p>{stateOf(parts.use) === 'planned' && !planned ? 'Not built yet.' : <PartValue of={parts.use}/>}</p>
  return <><PartNotes of={[['This agent',parts.use],['All agents',whole]]}/>
    <table className="numbers"><thead><tr>{['Model','Runs','Tokens in','Tokens out','Runs without tokens','Cost in USD, estimated','Runs without an estimate'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{use.map(one => <tr key={one.model}><td><Value of={one.model}/></td><td>{one.runs}</td><td>{known(one.input_tokens)}</td><td>{known(one.output_tokens)}</td><td>{one.without_tokens}</td>
        <td>{known(one.estimated_cost_usd,usd)}</td><td>{one.without_estimate}</td></tr>)}</tbody></table></>
}
