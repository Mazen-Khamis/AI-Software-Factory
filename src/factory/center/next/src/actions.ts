// The operations the page may start (IR-028, IR-035): the route of each, its one typed field, whether it needs the owner's
// authority (a session, FR-192), and the equivalent terminal command, shown in the dialog (FR-174) and never sent.
// The page sends identifiers in the path and the typed field in the body; the core checks everything again.

export type Ids = {project?:string, task?:string, run?:string, plan?:string, blocker?:string, head?:string}
export type Field = 'text'|'reason'|'note'
export type Operation = {
  label:string, path:(ids:Ids) => string, command:(ids:Ids) => string,
  field?:Field, owner?:boolean, kind?:string          // kind: the clause of the policy that must list it (ADR-0022 b)
}

export const LONGEST:Record<Field,number> = {text:4000, reason:500, note:500}   // characters, as routes.py bounds them
const project = (ids:Ids) => 'projects/' + encodeURIComponent(ids.project ?? '')

const table = {
  submitIntent: {label:'Submit intent', field:'text', path:ids => `${project(ids)}/intents/${ids.task}`,
    command:ids => `factory intent ${ids.task} "<text>"`},
  answerQuestions: {label:'Answer the questions', field:'text', path:ids => `${project(ids)}/intents/${ids.task}/answers`,
    command:ids => `factory intent ${ids.task} --answers "<file with the text>"`},
  continueDraft: {label:'Continue the draft', path:ids => `${project(ids)}/intents/${ids.task}/continue`, command:ids => `factory intent ${ids.task}`},
  rejectDraft: {label:'Reject the draft', field:'reason', path:ids => `${project(ids)}/intents/${ids.task}/reject`,
    command:ids => `factory intent ${ids.task} --reject --reason "<reason>"`},
  approveDraft: {label:'Approve the draft', owner:true, kind:'states', path:ids => `${project(ids)}/drafts/${ids.task}/heads/${ids.head}/approve`,
    command:ids => `factory approve task ${ids.task} --from draft/${ids.task} --draft-head ${ids.head}`},
  approvePlanDraft: {label:'Approve the plan', owner:true, kind:'plan', path:ids => `${project(ids)}/drafts/${ids.task}/heads/${ids.head}/plans/${ids.plan}/approve`,
    command:ids => `factory approve plan ${ids.plan} --from draft/${ids.task} --draft-head ${ids.head}`},
  approveStates: {label:'Approve the states', owner:true, kind:'states', path:ids => `${project(ids)}/tasks/${ids.task}/approve`,
    command:ids => `factory approve task ${ids.task}`},
  startRun: {label:'Start a run', path:ids => `${project(ids)}/tasks/${ids.task}/runs`, command:ids => `factory run ${ids.task}`},
  approveChange: {label:'Approve the change', owner:true, kind:'change', path:ids => `changes/${ids.run}/approve`,
    command:ids => `factory approve change ${ids.run}`},
  rejectChange: {label:'Reject the change', owner:true, kind:'change', field:'reason', path:ids => `changes/${ids.run}/reject`,
    command:ids => `factory reject ${ids.run} --reason "<reason>"`},
  mergeChange: {label:'Merge the change', path:ids => `changes/${ids.run}/merge`, command:ids => `factory merge ${ids.run}`},
  resumeRun: {label:'Resume the run', path:ids => `runs/${ids.run}/resume`, command:ids => `factory resume ${ids.run}`},
  verifyRun: {label:'Verify the run', path:ids => `runs/${ids.run}/verify`, command:ids => `factory verify ${ids.run}`},
  decideBlockerRetry: {label:'Retry', owner:true, kind:'decision', field:'note', path:ids => `${project(ids)}/blockers/${ids.blocker}/retry`,
    command:ids => `factory decide ${ids.blocker} retry --note "<note>"`},
  decideBlockerAbandon: {label:'Abandon', owner:true, kind:'decision', field:'note', path:ids => `${project(ids)}/blockers/${ids.blocker}/abandon`,
    command:ids => `factory decide ${ids.blocker} abandon --note "<note>"`},
  approvePlan: {label:'Approve the plan', owner:true, kind:'plan', path:ids => `${project(ids)}/plans/${ids.plan}/approve`,
    command:ids => `factory approve plan ${ids.plan}`},
  startPlan: {label:'Start the plan', path:ids => `${project(ids)}/plans/${ids.plan}/start`, command:ids => `factory plan run ${ids.plan}`},
  pausePlan: {label:'Pause the plan', owner:true, kind:'plan-control', field:'reason', path:ids => `${project(ids)}/plans/${ids.plan}/pause`,
    command:ids => `factory plan pause ${ids.plan} --reason "<reason>"`},
  resumePlan: {label:'Resume the plan', owner:true, kind:'plan-control', path:ids => `${project(ids)}/plans/${ids.plan}/resume`,
    command:ids => `factory plan resume ${ids.plan}`},
  closeSession: {label:'Close the session', owner:true, path:ids => `${project(ids)}/session/close`, command:() => 'factory session close'}
} satisfies Record<string,Operation>

export type Op = keyof typeof table
// An identifier is data: one that holds a sign a shell reads never gets into a command to copy (issue #154).
const plain = (ids:Ids):Ids => Object.fromEntries(Object.entries(ids).map(([name,value]) => [name, /^[\w./-]*$/.test(value ?? '') ? value : '?']))
export const operations = Object.fromEntries(Object.entries(table as Record<Op,Operation>).map(([op,operation]) =>
  [op, {...operation, command:(ids:Ids) => operation.command(plain(ids))}])) as Record<Op,Operation>
export const OPEN_SESSION = 'factory serve --session'       // what opens a session: only in the owner's terminal (ADR-0022)
export const FIELD_LABEL:Record<Field,string> = {text:'Text', reason:'Reason', note:'Note'}
