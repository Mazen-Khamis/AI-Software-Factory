// Who gave an approval: one of exactly three marks, from the two fields of the contract that say it (`approved_by`, `grade`).
import {readOnly} from './data'
import {Mark} from './Mark'

export type Signer = 'human'|'session'|'plan'
const MARKS:Record<Signer,string> = {human:readOnly ? '◉ Owner · human key' : '◉ You · human key', session:'◐ Session', plan:'▣ Plan · grade 1'}
const MEANS:Record<Signer,string> = {human:'Signed with the key only the owner holds.', session:'Signed with the key of a session the owner opened, inside its limits.',
  plan:'Approved by the rules of a plan the owner approved, for a change of grade 1.'}

// Undefined where the answer names no signer: then no mark is shown, and none is guessed.
export function signerOf({approved_by,grade}:{approved_by:'human'|'session'|null, grade:1|null}):Signer|undefined {
  return grade === 1 ? 'plan' : approved_by ?? undefined
}

export function SignerMark({of}:{of?:Signer}) {
  return of ? <Mark className={'signer-mark ' + of} means={MEANS[of]}>{MARKS[of]}</Mark> : <span className="dim">not available</span>
}
