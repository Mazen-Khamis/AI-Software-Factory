// The latest signatures of a project (vision, section 9): which record, what it covers, and who signed it, read from the chains
// of its tasks. Approvals and rejections only; a signature whose state has changed since is in no chain and not listed.
import type {Entry,Lifecycle} from '../generated/lifecycle'
import {PartValue,type Part} from './Availability'
import {Card} from './Card'
import {useResource} from './data'
import {SIGNERS} from './Engineering'
import {link} from './route'
import {SignerMark} from './Signer'
import {Resource,Status,Value,when} from './shared'

type Signature = {id:string, at:string, kind:keyof typeof SIGNERS, session:string|null, result:string, task:string, covers:string[]}
const SHOWN = 6

export function signaturesOf(chains:Lifecycle):Signature[] {
  const found = new Map<string,Signature>()
  const add = (id:string, at:string|null|undefined, signer:NonNullable<Entry['signer']>, result:string, task:string, covers:string) => {
    const known = found.get(id) ?? {id, at:at ?? '', kind:signer.kind, session:signer.session, result, task, covers:[]}
    if (!known.covers.includes(covers)) known.covers.push(covers)
    found.set(id,known)
  }
  for (const task of chains.tasks) for (const one of task.links) for (const entry of [...one.current,...one.history]) {
    if (entry.approval) add(entry.approval.id, entry.approval.at, entry.approval.signer, 'approved', task.id, one.id === 'tests' ? 'tests of ' + entry.id : entry.id)
    if (entry.signer) add(entry.id, entry.at, entry.signer, entry.result ?? 'signed', task.id, 'change of ' + (entry.run ?? task.id))
  }
  return [...found.values()].sort((a,b) => b.at.localeCompare(a.at))
}

// The latest, or `all`. `source`: whether the list of the projects could be read.
export function Signatures({projects,query,all,source = {state:'available', reason:null}}:{projects:string[], query:string, all?:boolean, source?:Part}) {
  return <Card title={all ? 'Decision history' : 'Recent signatures'}>{projects.map(id => <OfProject key={id} id={id} query={query} named={projects.length > 1} all={all}/>)}
    {!projects.length && <p className="dim"><PartValue of={source}>No project to show.</PartValue></p>}</Card>
}

function OfProject({id,query,named,all}:{id:string, query:string, named:boolean, all?:boolean}) {
  const loaded = useResource('lifecycle', 'projects/' + encodeURIComponent(id) + '/lifecycle' + query)
  return <article>{named && <h3>{id}</h3>}<Resource of={loaded} title={'Signatures of ' + id}>{chains => {
    const found = signaturesOf(chains), older = all ? 0 : found.length - SHOWN
    if (!found.length) return <p className="dim">Nothing is signed yet. An approval or a rejection appears here with the key that signed it.</p>
    return <><ul className="signatures">{found.slice(0,all ? undefined : SHOWN).map(one => <li key={one.id}>
      <SignerMark of={SIGNERS[one.kind]}/> <Status of={one.result}/> <a href={link({screen:'engineering', project:id, task:one.task, query})}><Value of={one.id}/></a>
      <br/><span className="dim">{one.at && when(one.at) + ' · '}{one.covers.join(', ')}{one.session && ' · ' + one.session}</span></li>)}</ul>
      {older > 0 && <p><a href={link({screen:'decisions', project:id, query, view:'history'})}>{older} older ones →</a></p>}</>
  }}</Resource></article>
}
