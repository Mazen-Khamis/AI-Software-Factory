// The drafts of a project (F2; FR-190, RC-018): the shape this page expects of GET /v0/projects/{project}/drafts (envelope
// resource "drafts") and of GET /v0/projects/{project}/drafts/{task} (resource "draft"). Written by hand while the contract
// holds no schema for them: every field name of the server the page reads is named in this file, so they are aligned here.

export type DraftState = 'questions'|'ready'|'approved'|'rejected'
export type DraftItem = {task:string, branch:string, state:DraftState, created:string}
export type DraftList = {drafts:DraftItem[]}
export type Question = {text:string, answer:string|null}
export type DraftContent = {requirements:string|null, tests:string|null, plan:string|null}
export type Draft = DraftItem & {intent:string, questions:Question[], content:DraftContent}

export const draftsPath = (project:string) => 'projects/' + encodeURIComponent(project) + '/drafts'
export const draftPath = (project:string, task:string) => draftsPath(project) + '/' + encodeURIComponent(task)

// Each state as shape, word and colour together (skill command-center-ui).
export const STATES:Record<DraftState,{word:string, tone:string}> = {
  questions:{word:'▲ Questions to answer', tone:'attention'}, ready:{word:'▲ Ready for your review', tone:'attention'},
  approved:{word:'● Approved', tone:'ok'}, rejected:{word:'■ Rejected · drafted again', tone:'blocked'}
}

export const CONTENT:[keyof DraftContent,string][] = [['requirements','Requirements'], ['tests','Tests'], ['plan','Plan']]

// The text answerQuestions sends (`factory intent --answers`): each open question, numbered as the drafter asked it, and
// its answer. Undefined while an open question has no answer yet.
export function answersText(questions:Question[], typed:Record<number,string>) {
  const open = questions.map((question,index) => ({question, index})).filter(({question}) => question.answer === null)
  if (!open.length || open.some(({index}) => !typed[index]?.trim())) return undefined
  return open.map(({question,index}) => `Question ${index + 1}: ${question.text}\nAnswer: ${typed[index].trim()}`).join('\n\n')
}
