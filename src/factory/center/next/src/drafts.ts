// The drafts of a project (F2; FR-190, RC-018): the shape of GET /v0/projects/{project}/drafts (envelope resource "drafts",
// listDrafts) and of GET /v0/projects/{project}/drafts/{task} (resource "draft", getDraft), as package 1 of C.1e serves them.
// Written by hand (only the fields the page reads): every field name of the server the page uses is named in this file.

import type {Draft as DraftSchema} from '../generated/draft'
import type {Plans} from '../generated/plans'
import {readOnly} from './data'

export type DraftState = 'drafting'|'questions'|'ready'|'approved'|'rejected'
// `merged`: an approved draft on the default branch, whose own branch the core deletes (issue #148)
export type DraftItem = {task:string, branch:string, state:DraftState, created:string, waits_for:'drafter'|'owner'|null,
  merged:{commit:string, pull_request:number|null, plan:string|null}|null}
export type DraftList = {drafts:DraftItem[], unreadable:{branch:string, text:string}[]}
export type Question = {number:number, text:string, assumption:string|null, answer:string|null}
export type DraftFile = {path:string, text:string}
// null while the branch holds no draft yet (states drafting, questions and rejected)
export type DraftContent = {requirements:DraftFile[], tasks:DraftFile[], tests:DraftFile[], plan:DraftFile|null}
// null unless the draft is a plan of several tasks (issue #150): what the human approves with it (FR-181)
export type DraftPlan = {plan:string, goal:string, tasks:{id:string, purpose:string, after:string[], allowed_paths:string[]}[], attempts_max:number,
  budget:{minutes:number, cost_usd:number|null, basis:string}, team:Plans['plans'][number]['team']}
export type Draft = DraftItem & {job?:DraftSchema['job'], refusal?:DraftSchema['refusal'], head:string, requirement:string|null, rejections:number, phase_due:'questions'|'draft'|null, intent:string, questions:Question[],
  answers:string|null, content:DraftContent|null, plan:DraftPlan|null}

export const draftsPath = (project:string) => 'projects/' + encodeURIComponent(project) + '/drafts'
export const draftPath = (project:string, task:string) => draftsPath(project) + '/' + encodeURIComponent(task)

// Each state as shape, word and colour together (skill command-center-ui).
export const STATES:Record<DraftState,{word:string, tone:string}> = {
  drafting:{word:'● With the drafter', tone:'ok'}, questions:{word:'▲ Questions to answer', tone:'attention'}, ready:{word:readOnly ? '▲ Ready for review' : '▲ Ready for your review', tone:'attention'},
  approved:{word:'● Approved', tone:'ok'}, rejected:{word:'■ Rejected', tone:'blocked'}
}

// The state in full: what the drafter does next, or with which pull request an approved draft was merged.
export function stateWord(draft:Pick<DraftItem,'state'|'merged'|'waits_for'> & {phase_due?:Draft['phase_due']}) {
  const word = STATES[draft.state]?.word ?? draft.state
  if (draft.merged) return word + ' and merged' + (draft.merged.pull_request ? ' (PR #' + draft.merged.pull_request + ')' : '')
  if (draft.state === 'drafting' && draft.phase_due) return word + (draft.phase_due === 'questions' ? ' · its questions are due' : ' · the draft is due')
  if (draft.state === 'rejected') return word + (draft.waits_for === 'drafter' ? ' · drafted again' : ' · no draft follows')
  return word
}

export const CONTENT:[keyof DraftContent,string][] = [['requirements','Requirements'], ['tasks','Tasks'], ['tests','Tests'], ['plan','Plan']]

// The files of one part of the content, an empty list for "none".
export function filesOf(content:DraftContent|null, part:keyof DraftContent):DraftFile[] {
  const files = content?.[part] ?? []
  return Array.isArray(files) ? files : [files]
}

// The text answerQuestions sends (`factory intent --answers`): each open question with the drafter's number and its answer.
// Undefined while an open question has no answer yet.
export function answersText(questions:Question[], typed:Record<number,string>) {
  const open = questions.filter(question => question.answer === null)
  if (!open.length || open.some(question => !typed[question.number]?.trim())) return undefined
  return open.map(question => `Question ${question.number}: ${question.text}\nAnswer: ${typed[question.number].trim()}`).join('\n\n')
}
