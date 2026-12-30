// Written by tools/make_page_actions.py from the action catalog, src/factory/application/actions.py (FR-196). Do not edit it here.
// The operations the page may start (IR-028, IR-035): the route of each, its one typed field, whether it needs the owner's
// authority (a session, FR-192), its class and effect, and the equivalent terminal command, shown in the dialog (FR-174) and never sent.
// The page sends identifiers in the path and the typed field in the body; the core checks everything again.

export type Ids = {project?:string, task?:string, run?:string, plan?:string, blocker?:string, head?:string, prepared?:string, name?:string, confidentiality?:string}
export type Field = 'text'|'reason'|'note'|'question'|'description'
type Class = 'read_only'|'pre_authorised'|'approval_required'
type Entry = {label:string, class:Class, effect:string, route:string, typed:string,
  field?:Field, owner?:boolean, kinds?:string[]}             // kinds: what the policy must list for it (ADR-0022 b)
export type Operation = Omit<Entry,'route'|'typed'> & {path:(ids:Ids) => string, command:(ids:Ids) => string}

export const LONGEST:Record<Field,number> = {"text": 4000, "reason": 500, "question": 2000, "note": 500, "description": 2000}   // characters
export const CLASS_LABEL:Record<Class,string> = {read_only:'Read-only', pre_authorised:'Pre-authorised', approval_required:'Approval required'}

const table = {
  "submitIntent": {"label": "Submit intent", "class": "pre_authorised", "effect": "Writes the intent to a draft branch and starts the drafting agent; nothing is in force before an approval.", "route": "projects/{project}/intents/{task}", "typed": "factory intent {task} \"<text>\"", "field": "text"},
  "answerQuestions": {"label": "Answer the questions", "class": "pre_authorised", "effect": "Writes the answers to the draft branch and lets the drafting agent go on.", "route": "projects/{project}/intents/{task}/answers", "typed": "factory intent {task} --answers \"<file with the text>\"", "field": "text"},
  "continueDraft": {"label": "Continue the draft", "class": "pre_authorised", "effect": "Writes what the drafting agent returned, or starts it again if nothing usable came back.", "route": "projects/{project}/intents/{task}/continue", "typed": "factory intent {task}"},
  "rejectDraft": {"label": "Reject the draft", "class": "pre_authorised", "effect": "Writes the reason to the draft branch; the drafting agent may draft again.", "route": "projects/{project}/intents/{task}/reject", "typed": "factory intent {task} --reject --reason \"<reason>\"", "field": "reason"},
  "startRun": {"label": "Start a run", "class": "pre_authorised", "effect": "Writes the work order of the task and starts its coding agent once.", "route": "projects/{project}/tasks/{task}/runs", "typed": "factory run {task}"},
  "resumeRun": {"label": "Resume the run", "class": "pre_authorised", "effect": "Follows a started run to its evidence or its blocker; starts no agent.", "route": "runs/{run}/resume", "typed": "factory resume {run}"},
  "verifyRun": {"label": "Verify the run", "class": "pre_authorised", "effect": "Follows the verification of a completed run to its evidence.", "route": "runs/{run}/verify", "typed": "factory verify {run}"},
  "startPlan": {"label": "Start the plan", "class": "pre_authorised", "effect": "Starts the tasks of the approved plan in order, within its budget, and merges what is approved.", "route": "projects/{project}/plans/{plan}/start", "typed": "factory plan run {plan}"},
  "mergeChange": {"label": "Merge the change", "class": "pre_authorised", "effect": "Merges the approved change into the default branch if every condition holds.", "route": "changes/{run}/merge", "typed": "factory merge {run}"},
  "closeSession": {"label": "Close the session", "class": "pre_authorised", "effect": "Writes the end of the session and deletes its key.", "route": "projects/{project}/session/close", "typed": "factory session close", "owner": true, "kinds": []},
  "askGeneralManager": {"label": "Ask the General Manager", "class": "pre_authorised", "effect": "Sends the question and what the core reads for it to the model; writes the answer and what it prepares on this machine.", "route": "manager/questions", "typed": "factory gm ask --file \"<file with the question>\"", "field": "question"},
  "askOperationsManager": {"label": "Ask the Operations Manager", "class": "pre_authorised", "effect": "Sends the question and what the core reads of this project for it to the model; writes the answer and what it prepares on this machine.", "route": "projects/{project}/manager/questions", "typed": "factory ops ask --file \"<file with the question>\"", "field": "question"},
  "newGeneralConversation": {"label": "New conversation", "class": "pre_authorised", "effect": "Deletes the conversation with the General Manager on this machine and starts an empty one; its cost of the day stays.", "route": "manager/conversations", "typed": "factory gm new"},
  "newOperationsConversation": {"label": "New conversation", "class": "pre_authorised", "effect": "Deletes the conversation with the Operations Manager of the project on this machine and starts an empty one; its cost of the day stays.", "route": "projects/{project}/manager/conversations", "typed": "factory ops new"},
  "dismissGeneralAction": {"label": "Dismiss the prepared action", "class": "pre_authorised", "effect": "Marks one prepared action of the General Manager on this machine as dismissed.", "route": "manager/prepared/{prepared}/dismiss", "typed": "factory gm dismiss {prepared}"},
  "dismissOperationsAction": {"label": "Dismiss the prepared action", "class": "pre_authorised", "effect": "Marks one prepared action of the Operations Manager on this machine as dismissed.", "route": "projects/{project}/manager/prepared/{prepared}/dismiss", "typed": "factory ops dismiss {prepared}"},
  "approveStates": {"label": "Approve the states", "class": "approval_required", "effect": "Signs the frame, the requirement, the task and its tests as they are on the default branch; the task may then start.", "route": "projects/{project}/tasks/{task}/heads/{head}/approve", "typed": "factory approve task {task}", "owner": true, "kinds": ["states"]},
  "approveDraft": {"label": "Approve the draft", "class": "approval_required", "effect": "Merges the draft into the default branch and signs its requirement, its task and its tests; the task may then start.", "route": "projects/{project}/drafts/{task}/heads/{head}/approve", "typed": "factory approve task {task} --from draft/{task} --draft-head {head}", "owner": true, "kinds": ["states"]},
  "approvePlan": {"label": "Approve the plan", "class": "approval_required", "effect": "Signs the plan with its budget and the states of all its tasks; its tasks may then start.", "route": "projects/{project}/plans/{plan}/heads/{head}/approve", "typed": "factory approve plan {plan}", "owner": true, "kinds": ["plan"]},
  "approvePlanDraft": {"label": "Approve the plan", "class": "approval_required", "effect": "Merges the draft into the default branch and signs the plan with its budget and all its tasks.", "route": "projects/{project}/drafts/{task}/heads/{head}/plans/{plan}/approve", "typed": "factory approve plan {plan} --from draft/{task} --draft-head {head}", "owner": true, "kinds": ["plan", "states"]},
  "approveChange": {"label": "Approve the change", "class": "approval_required", "effect": "Signs the change of the run with its evidence; it may then be merged.", "route": "changes/{run}/approve", "typed": "factory approve change {run}", "owner": true, "kinds": ["change"]},
  "rejectChange": {"label": "Reject the change", "class": "approval_required", "effect": "Signs the rejection of the change and closes its pull request; it is not taken back.", "route": "changes/{run}/reject", "typed": "factory reject {run} --reason \"<reason>\"", "field": "reason", "owner": true, "kinds": ["change"]},
  "decideBlockerRetry": {"label": "Retry", "class": "approval_required", "effect": "Signs the decision: retry allows a new start of the task, abandon only after a new approval of its states.", "route": "projects/{project}/blockers/{blocker}/retry", "typed": "factory decide {blocker} retry --note \"<note>\"", "field": "note", "owner": true, "kinds": ["decision"]},
  "decideBlockerAbandon": {"label": "Abandon", "class": "approval_required", "effect": "Signs the decision: retry allows a new start of the task, abandon only after a new approval of its states.", "route": "projects/{project}/blockers/{blocker}/abandon", "typed": "factory decide {blocker} abandon --note \"<note>\"", "field": "note", "owner": true, "kinds": ["decision"]},
  "pausePlan": {"label": "Pause the plan", "class": "approval_required", "effect": "Records a pause: nothing of the plan starts or merges until it is resumed.", "route": "projects/{project}/plans/{plan}/pause", "typed": "factory plan pause {plan} --reason \"<reason>\"", "field": "reason", "owner": true, "kinds": ["plan-control"]},
  "resumePlan": {"label": "Resume the plan", "class": "approval_required", "effect": "Records the end of the pause; the tasks of the plan may start and merge again.", "route": "projects/{project}/plans/{plan}/resume", "typed": "factory plan resume {plan}", "owner": true, "kinds": ["plan-control"]},
  "project-create": {"label": "Create a project", "class": "approval_required", "effect": "Creates the repository on GitHub with your login, clones it, sets it up as a project, pushes it and registers it; the command center gives the command for the terminal and creates nothing.", "route": "new-projects/{name}/{confidentiality}", "typed": "factory project create {name} --confidentiality {confidentiality} --description \"<description>\"", "field": "description"}
} satisfies Record<string,Entry>

export type Op = keyof typeof table
// {name} in a route or a command stands for the identifier of that name.
const fill = (text:string, ids:Ids, form:(value:string) => string) => text.replace(/\{(\w+)\}/g, (_,name) => form(ids[name as keyof Ids] ?? ''))
// An identifier is data: one that holds a sign a shell reads never gets into a command to copy (issue #154).
const plain = (value:string) => /^[\w./-]*$/.test(value) ? value : '?'
export const operations = Object.fromEntries(Object.entries(table as Record<Op,Entry>).map(([op,{route,typed,...entry}]) =>
  [op, {...entry, path:(ids:Ids) => fill(route,ids,encodeURIComponent), command:(ids:Ids) => fill(typed,ids,plain)}])) as Record<Op,Operation>
export const OPEN_SESSION = 'factory serve --session'       // what opens a session: only in the owner's terminal (ADR-0022)
export const FIELD_LABEL:Record<Field,string> = {text:'Text', reason:'Reason', note:'Note', question:'Question', description:'Description'}
