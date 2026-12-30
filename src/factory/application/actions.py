"""The action catalog (FR-196, ADR-0025): every action of the factory, defined once, as data.

The routes of the command center, its jobs and what goes on without a click take what they know of an action from here;
`tools/make_page_actions.py` writes the list of the page from it. The parser of the command line stays by hand. The test
tests/unit/test_actions.py compares the catalog with the parser, the routes, the contract and the page in both directions.

**The catalog describes, it permits nothing.** No check of the core, no policy and no gate reads it: the operation an
entry points to decides by itself, whatever the entry says.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial

READ_ONLY = "read_only"                         # changes nothing of a project, of GitHub or of what another action reads
PRE_AUTHORISED = "pre_authorised"               # changes something and needs no new decision, or puts nothing in force
APPROVAL_REQUIRED = "approval_required"         # the person decides this one case

NOBODY, RECORDING, SESSION, HUMAN = "nobody", "recording key", "session key", "human key"
HUMAN_OR_SESSION = "human key, or session key under the policy"
RECORDING_AT_WORD = "recording key, at the person's word"
RECORDING_AND_GRADE_1 = "recording key; session key for an approval of grade 1"

GENERAL_MANAGER, OPERATIONS_MANAGER = "general-manager", "operations-manager"
MANAGERS = (GENERAL_MANAGER, OPERATIONS_MANAGER)

_ID = r"\d{8}T\d{6}Z-[0-9a-f]{6}"


@dataclass(frozen=True)
class Input:
    """One input of an action: an identifier with its form, or a text a person types with its bound."""

    name: str
    pattern: str | None = None                  # the regular expression of an identifier; None for a typed text
    longest: int | None = None                  # characters of a typed text, as the command center bounds it
    choices: tuple[str, ...] = ()               # the values, where it is one of a few


PROJECT, TASK, RUN = Input("project", r"[\w.-]+"), Input("task", r"TASK-\d{4}"), Input("run", rf"RUN-{_ID}")
PLAN, BLOCKER, HEAD = Input("plan", rf"PLN-{_ID}"), Input("blocker", rf"BLK-{_ID}"), Input("head", r"[0-9a-f]{40}")
DECISION = Input("decision", "retry|abandon", choices=("retry", "abandon"))
TEXT, REASON, NOTE = Input("text", longest=4000), Input("reason", longest=500), Input("note", longest=500)
QUESTION, PREPARED = Input("question", longest=2000), Input("prepared", rf"PRA-{_ID}")
FOLDER, COMMIT = Input("folder"), r"[0-9a-f]{40}"
# the name of a new project: of a repository, a folder and a frame at once, so none that Windows keeps for a device
NEW_PROJECT = Input("name", r"(?!(?:con|prn|aux|nul|com\d|lpt\d)(?![a-z0-9-]))[a-z0-9][a-z0-9-]{0,99}")
CONFIDENTIALITY = Input("confidentiality", "open|restricted|local", choices=("open", "restricted", "local"))
DESCRIPTION = Input("description", longest=2000)


@dataclass(frozen=True)
class Action:
    """One action. In `route`, `typed`, `words` and `without_click`, `{name}` stands for the input of that name."""

    id: str                                     # the operation id of the page and the contract; kebab-case if terminal only
    title: str
    action_class: str                           # READ_ONLY, PRE_AUTHORISED or APPROVAL_REQUIRED
    command: str | None                         # the words of the subcommand; None where no command does it
    effect: str                                 # what it changes, in one sentence
    function: str                               # what does it: module and name
    typed: str | None = None                    # what a person types after `factory`, as the page shows it
    inputs: tuple[Input, ...] = ()              # one that `typed` does not name may be left out; `project` is there --project
    options: tuple[str, ...] = ()               # the options of the command that `typed` and `words` do not name
    bound_to: str | None = None                 # the state the person saw; only a `head` among the inputs is compared by the core today
    policy_kinds: tuple[str, ...] = ()          # what the signed policy must list for a session (ADR-0022, b)
    signed_by: str = NOBODY
    reason_required: bool = False
    owner: bool = False                         # the page needs an open session for it (FR-192)
    prepared_by: tuple[str, ...] = ()           # the managers that may prepare it (FR-199)
    route: str | None = None                    # the POST of the command center, as the contract names it
    words: tuple[str, ...] = ()                 # what the server hands to the core for it (IR-035)
    long: bool = False                          # the core works for minutes: the server answers with a job (C.1d)
    without_click: tuple[str, ...] = ()         # the words where it goes on without a click in a session (FR-191); else empty


def _read(command: str, title: str, function: str, effect: str, **more) -> Action:
    return Action(command.replace(" ", "-"), title, READ_ONLY, command, effect, "factory.application." + function,
                  **{"typed": command, **more})


_routine = partial(Action, action_class=PRE_AUTHORISED)
_approval = partial(Action, action_class=APPROVAL_REQUIRED)
_INTENT, _PLAN = "/v0/projects/{project}/intents/{task}", "/v0/projects/{project}/plans/{plan}"
_WORKSPACE_MANAGER, _PROJECT_MANAGER = "/v0/manager", "/v0/projects/{project}/manager"
_DRAFT = "/v0/projects/{project}/drafts/{task}/heads/{head}"
_FROM_DRAFT = ("--from", "draft/{task}", "--draft-head", "{head}", "--session")

CATALOG = (
    # ---------------------------------------------------------------- read only
    _read("doctor", "Check the environment", "setup.doctor", "Shows what is missing on this machine and in the project.", options=("--local",)),
    _read("inbox", "Show what waits", "read.inbox", "Shows everything that waits for the person."),
    _read("status", "Show the runs", "read.status", "Shows the runs with what the records and GitHub say about each.", options=("--all",)),
    _read("chain", "Show a chain", "read.chain", "Shows the chain of a requirement from its text to its merge.",
          typed="chain {requirement}", inputs=(Input("requirement", r"REQ-\d{4}"),)),
    _read("overview", "Show the project", "read.overview", "Shows the state of the project with a traffic light."),
    _read("portfolio", "Show all projects", "read.portfolio", "Shows every registered project with one inbox."),
    _read("workflow", "Show the stages", "read.workflow", "Shows the stages of each task, or of the one that is named.", inputs=(TASK,)),
    _read("graph", "Show the code graph", "read.graph", "Shows the graph of the code that Graphify wrote."),
    _read("use", "Show the use", "read.use", "Shows the tokens and the estimated cost per access and model."),
    _read("look", "Look at GitHub", "platform_look.look", "Shows what GitHub says about the runs that are not over."),
    _read("roles", "Show the roles", "read.roles_catalog", "Shows the roles of a project agent team."),
    _read("shipped", "Check the shipped files", "setup.shipped", "Shows whether a replacement of the shipped files was right.",
          typed="shipped --before {before} --factory {factory}", inputs=(Input("before", COMMIT), Input("factory", COMMIT)),
          options=("--factory-repo",)),
    _read("plan list", "Show the plans", "plan.plan_list", "Shows every plan of the project with its tasks and its budget."),
    _read("plan status", "Show a plan", "plan.plan_status", "Shows the tasks of a plan and the budget used.",
          typed="plan status {plan}", inputs=(PLAN,)),
    _read("session status", "Show the session", "session.session_status", "Shows whether a session is open and until when."),
    _read("projects list", "Show the registry", "projects.projects_list", "Shows the registered projects."),
    _read("gm proposals", "Show the proposals", "gm.gm_proposals", "Shows the open proposals of the General Manager.", options=("--all",)),
    _read("gm show", "Show the General Manager", "managers.gm_show", "Shows the conversation with the General Manager, its cost and what it prepared."),
    _read("ops show", "Show the Operations Manager", "managers.ops_show",
          "Shows the conversation with the Operations Manager of the project, its cost and what it prepared."),
    Action("draft-list", "Show the drafts", READ_ONLY, None, "Shows every draft of the project with its state.",
           "factory.application.drafts.draft_list"),
    Action("draft-show", "Show a draft", READ_ONLY, None, "Shows a draft with its intent, its questions, the answers and its files.",
           "factory.application.drafts.draft_show", inputs=(TASK,)),
    Action("serve", "Serve the command center", READ_ONLY, "serve", "Shows the projects in the browser until it is stopped.",
           "factory.center.server.start", typed="serve", options=("--mock", "--port")),
    Action("init-dry-run", "Show the plan of a set-up", READ_ONLY, "init", "Shows the steps that would set up the project.",
           "factory.application.setup.init", typed="init --dry-run", options=("--agent", "--confidentiality")),
    Action("ship-dry-run", "Show the plan of a replacement", READ_ONLY, "ship", "Shows the shipped files that would be replaced.",
           "factory.application.ship.ship", typed="ship --dry-run"),
    Action("askAssistant", "Ask the assistant", READ_ONLY, None, "Answers a question from what the core reads, with a model.",
           "factory.center.assistant.answer", inputs=(Input("question"),), route="/v0/ask"),

    # ---------------------------------------------------------- pre-authorised
    _routine("submitIntent", "Submit intent", command="intent", typed='intent {task} "<text>"', inputs=(PROJECT, TASK, TEXT),
             effect="Writes the intent to a draft branch and starts the drafting agent; nothing is in force before an approval.",
             function="factory.application.intent.intent", options=("--model", "--poll"), bound_to="no draft of the task",
             signed_by=RECORDING, prepared_by=MANAGERS, route=_INTENT, words=("intent", "{task}", "--file", "{text}"), long=True),
    _routine("answerQuestions", "Answer the questions", command="intent", typed='intent {task} --answers "<file with the text>"',
             effect="Writes the answers to the draft branch and lets the drafting agent go on.", inputs=(PROJECT, TASK, TEXT),
             function="factory.application.intent.intent", options=("--poll",), bound_to="the open questions of the draft",
             signed_by=RECORDING, prepared_by=MANAGERS, route=_INTENT + "/answers", words=("intent", "{task}", "--answers", "{text}"),
             long=True),
    _routine("continueDraft", "Continue the draft", command="intent", typed="intent {task}", inputs=(PROJECT, TASK),
             effect="Writes what the drafting agent returned, or starts it again if nothing usable came back.",
             function="factory.application.intent.intent", options=("--poll",), bound_to="the head of the draft",
             signed_by=RECORDING, route=_INTENT + "/continue", words=("intent", "{task}"), long=True,
             without_click=("intent", "{task}", "--collect")),
    _routine("rejectDraft", "Reject the draft", command="intent", typed='intent {task} --reject --reason "<reason>"',
             effect="Writes the reason to the draft branch; the drafting agent may draft again.", inputs=(PROJECT, TASK, REASON),
             function="factory.application.intent.intent", options=("--poll",), bound_to="the head of the draft", signed_by=RECORDING,
             reason_required=True, route=_INTENT + "/reject", words=("intent", "{task}", "--reject", "--reason={reason}")),
    _routine("startRun", "Start a run", command="run", typed="run {task}", inputs=(PROJECT, TASK),
             effect="Writes the work order of the task and starts its coding agent once.", function="factory.application.task.run",
             options=("--poll",), bound_to="the approved states of the task", signed_by=RECORDING,
             route="/v0/projects/{project}/tasks/{task}/runs", words=("run", "{task}", "--no-wait"), long=True),
    _routine("resumeRun", "Resume the run", command="resume", typed="resume {run}", inputs=(RUN,),
             effect="Follows a started run to its evidence or its blocker; starts no agent.", function="factory.application.task.resume",
             options=("--poll",), bound_to="the run", signed_by=RECORDING, route="/v0/runs/{run}/resume", words=("resume", "{run}"),
             long=True, without_click=("resume", "{run}")),
    _routine("verifyRun", "Verify the run", command="verify", typed="verify {run}", inputs=(RUN,),
             effect="Follows the verification of a completed run to its evidence.", function="factory.application.task.verify",
             options=("--poll",), bound_to="the run", signed_by=RECORDING, route="/v0/runs/{run}/verify", words=("verify", "{run}"),
             long=True),
    _routine("startPlan", "Start the plan", command="plan run", typed="plan run {plan}", inputs=(PROJECT, PLAN),
             effect="Starts the tasks of the approved plan in order, within its budget, and merges what is approved.",
             function="factory.application.plan_work.plan_run", options=("--poll",), bound_to="the approved states of the plan",
             policy_kinds=("plan-change",), signed_by=RECORDING_AND_GRADE_1, prepared_by=MANAGERS, route=_PLAN + "/start",
             words=("plan", "run", "{plan}"), without_click=("plan", "run", "{plan}")),
    _routine("mergeChange", "Merge the change", command="merge", typed="merge {run}", inputs=(RUN,),
             effect="Merges the approved change into the default branch if every condition holds.", bound_to="the approved change",
             function="factory.application.change.merge", signed_by=RECORDING, route="/v0/changes/{run}/merge", words=("merge", "{run}"),
             long=True),
    _routine("closeSession", "Close the session", command="session close", typed="session close", inputs=(PROJECT,),
             effect="Writes the end of the session and deletes its key.", function="factory.application.session.session_close",
             bound_to="the open session", signed_by=SESSION, owner=True, route="/v0/projects/{project}/session/close",
             words=("session", "close", "--session")),
    _routine("merge-owner", "Merge a change of the owner", command="merge", typed="merge owner {branch}",
             effect="Merges the pull request of a signed owner branch into the default branch.", bound_to="the signed owner commit",
             inputs=(Input("branch", r"owner/.+"),), function="factory.application.change.merge_owner"),
    _routine("pull", "Follow the default branch", command="pull", typed="pull",
             effect="Brings the local default branch forward to the one of GitHub.", function="factory.application.default_branch.pull",
             without_click=("pull",)),
    _routine("export", "Export a public view", command="export", typed='export --public "{folder}"', inputs=(FOLDER,),
             effect="Writes a read-only snapshot of an open project into a folder.", function="factory.center.export.write"),
    _routine("gm-run", "Run the General Manager", command="gm run", typed="gm run", options=("--schedule",),
             effect="Asks the model of the General Manager once and writes its proposals on this machine.",
             function="factory.application.gm.gm_run"),
    _routine("gm-dismiss", "Dismiss a proposal", command="gm dismiss", typed="gm dismiss {proposal}",
             inputs=(Input("proposal", rf"PRP-{_ID}"),), effect="Marks one proposal on this machine as dismissed.",
             function="factory.application.gm.gm_dismiss"),
    _routine("askGeneralManager", "Ask the General Manager", command="gm ask", typed='gm ask --file "<file with the question>"',
             effect="Sends the question and what the core reads for it to the model; writes the answer and what it prepares on this machine.",
             function="factory.application.managers.gm_ask", inputs=(QUESTION,), route=_WORKSPACE_MANAGER + "/questions",
             words=("gm", "ask", "--file", "{question}"), long=True),
    _routine("askOperationsManager", "Ask the Operations Manager", command="ops ask", typed='ops ask --file "<file with the question>"',
             effect="Sends the question and what the core reads of this project for it to the model; writes the answer and what it "
                    "prepares on this machine.",
             function="factory.application.managers.ops_ask", inputs=(PROJECT, QUESTION), route=_PROJECT_MANAGER + "/questions",
             words=("ops", "ask", "--file", "{question}"), long=True),
    _routine("newGeneralConversation", "New conversation", command="gm new", typed="gm new",
             effect="Deletes the conversation with the General Manager on this machine and starts an empty one; its cost of the day stays.",
             function="factory.application.managers.gm_new", route=_WORKSPACE_MANAGER + "/conversations", words=("gm", "new")),
    _routine("newOperationsConversation", "New conversation", command="ops new", typed="ops new", inputs=(PROJECT,),
             effect="Deletes the conversation with the Operations Manager of the project on this machine and starts an empty one; its cost "
                    "of the day stays.",
             function="factory.application.managers.ops_new", route=_PROJECT_MANAGER + "/conversations", words=("ops", "new")),
    _routine("dismissGeneralAction", "Dismiss the prepared action", command="gm dismiss", typed="gm dismiss {prepared}", inputs=(PREPARED,),
             effect="Marks one prepared action of the General Manager on this machine as dismissed.",
             function="factory.application.managers.gm_dismiss_prepared", route=_WORKSPACE_MANAGER + "/prepared/{prepared}/dismiss",
             words=("gm", "dismiss", "{prepared}")),
    _routine("dismissOperationsAction", "Dismiss the prepared action", command="ops dismiss", typed="ops dismiss {prepared}",
             inputs=(PROJECT, PREPARED), effect="Marks one prepared action of the Operations Manager on this machine as dismissed.",
             function="factory.application.managers.ops_dismiss", route=_PROJECT_MANAGER + "/prepared/{prepared}/dismiss",
             words=("ops", "dismiss", "{prepared}")),
    _routine("projects-add", "Register a project", command="projects add", typed='projects add "{folder}"', inputs=(FOLDER,),
             effect="Adds the folder of a clone to the registry of this machine.", function="factory.application.projects.projects_add"),
    _routine("projects-remove", "Forget a project", command="projects remove", typed="projects remove {project}", inputs=(PROJECT,),
             effect="Takes a project out of the registry of this machine and deletes nothing else.",
             function="factory.application.projects.projects_remove"),

    # ------------------------------------------------------- approval required
    _approval("approveStates", "Approve the states", command="approve task", typed="approve task {task}", inputs=(PROJECT, TASK, HEAD),
              effect="Signs the frame, the requirement, the task and its tests as they are on the default branch; the task may then start.",
              function="factory.application.task.approve_task", options=("--note", "--poll", "--again"),
              bound_to="the states of the task on the default branch", policy_kinds=("states",), signed_by=HUMAN_OR_SESSION, owner=True,
              route="/v0/projects/{project}/tasks/{task}/heads/{head}/approve",
              words=("approve", "task", "{task}", "--shown", "{head}", "--session")),
    _approval("approveDraft", "Approve the draft", command="approve task",
              typed="approve task {task} --from draft/{task} --draft-head {head}", inputs=(PROJECT, TASK, HEAD),
              effect="Merges the draft into the default branch and signs its requirement, its task and its tests; the task may then start.",
              function="factory.application.task.approve_task", options=("--note", "--poll"), bound_to="the head of the draft",
              policy_kinds=("states",), signed_by=HUMAN_OR_SESSION, owner=True, route=_DRAFT + "/approve",
              words=("approve", "task", "{task}", *_FROM_DRAFT)),
    _approval("approvePlan", "Approve the plan", command="approve plan", typed="approve plan {plan}", inputs=(PROJECT, PLAN, HEAD),
              effect="Signs the plan with its budget and the states of all its tasks; its tasks may then start.",
              function="factory.application.plan.approve_plan", options=("--note", "--poll"),
              bound_to="the states of the plan on the default branch", policy_kinds=("plan",), signed_by=HUMAN_OR_SESSION, owner=True,
              route=_PLAN + "/heads/{head}/approve", words=("approve", "plan", "{plan}", "--shown", "{head}", "--session")),
    _approval("approvePlanDraft", "Approve the plan", command="approve plan",
              typed="approve plan {plan} --from draft/{task} --draft-head {head}", inputs=(PROJECT, TASK, HEAD, PLAN),
              effect="Merges the draft into the default branch and signs the plan with its budget and all its tasks.",
              function="factory.application.plan.approve_plan", options=("--note", "--poll"), bound_to="the head of the draft",
              policy_kinds=("plan", "states"), signed_by=HUMAN_OR_SESSION, owner=True, route=_DRAFT + "/plans/{plan}/approve",
              words=("approve", "plan", "{plan}", *_FROM_DRAFT), long=True),
    _approval("approveChange", "Approve the change", command="approve change", typed="approve change {run}", inputs=(RUN,),
              effect="Signs the change of the run with its evidence; it may then be merged.",
              function="factory.application.change.approve_change_command", options=("--note", "--session"),
              bound_to="the change of the run with its latest passed evidence", policy_kinds=("change",), signed_by=HUMAN_OR_SESSION,
              owner=True, route="/v0/changes/{run}/approve"),
    _approval("rejectChange", "Reject the change", command="reject", typed='reject {run} --reason "<reason>"', inputs=(RUN, REASON),
              effect="Signs the rejection of the change and closes its pull request; it is not taken back.",
              function="factory.application.change.reject", options=("--session",), bound_to="the change of the run",
              policy_kinds=("change",), signed_by=HUMAN_OR_SESSION, reason_required=True, owner=True, route="/v0/changes/{run}/reject"),
    _approval("decideBlocker", "Decide the blocker", command="decide", typed='decide {blocker} {decision} --note "<note>"',
              effect="Signs the decision: retry allows a new start of the task, abandon only after a new approval of its states.",
              inputs=(PROJECT, BLOCKER, DECISION, NOTE), function="factory.application.change.decide", bound_to="the open blocker",
              policy_kinds=("decision",), signed_by=HUMAN_OR_SESSION, reason_required=True, owner=True,
              route="/v0/projects/{project}/blockers/{blocker}/{decision}",
              words=("decide", "{blocker}", "{decision}", "--note={note}", "--session")),
    _approval("pausePlan", "Pause the plan", command="plan pause", typed='plan pause {plan} --reason "<reason>"',
              effect="Records a pause: nothing of the plan starts or merges until it is resumed.", inputs=(PROJECT, PLAN, REASON),
              function="factory.application.plan.plan_pause", bound_to="the state of the plan", policy_kinds=("plan-control",),
              signed_by=RECORDING_AT_WORD, reason_required=True, owner=True, prepared_by=MANAGERS, route=_PLAN + "/pause",
              words=("plan", "pause", "{plan}", "--reason={reason}", "--session")),
    _approval("resumePlan", "Resume the plan", command="plan resume", typed="plan resume {plan}", inputs=(PROJECT, PLAN),
              effect="Records the end of the pause; the tasks of the plan may start and merge again.",
              function="factory.application.plan.plan_resume", options=("--reason",), bound_to="the state of the plan",
              policy_kinds=("plan-control",), signed_by=RECORDING_AT_WORD, owner=True, prepared_by=MANAGERS, route=_PLAN + "/resume",
              words=("plan", "resume", "{plan}", "--session")),
    _approval("project-create", "Create a project", command="project create",
              typed='project create {name} --confidentiality {confidentiality} --description "<description>"',
              effect="Creates the repository on GitHub with your login, clones it, sets it up as a project, pushes it and registers it; "
                     "the command center gives the command for the terminal and creates nothing.",
              inputs=(NEW_PROJECT, CONFIDENTIALITY, DESCRIPTION), function="factory.application.project_create.project_create",
              options=("--agent",), bound_to="a name that no registered project has", signed_by=HUMAN, prepared_by=(GENERAL_MANAGER,),
              route="/v0/new-projects/{name}/{confidentiality}",
              words=("project", "create", "{name}", "--confidentiality", "{confidentiality}", "--description={description}", "--session")),
    _approval("session-open", "Open a session", command="session open", typed="session open", options=("--plan",),
              effect="Makes a key that signs for the person under the policy for a limited time.", signed_by=HUMAN,
              function="factory.application.session.session_open"),
    _approval("serve-session", "Serve with a session", command="serve", typed="serve --session", options=("--port",), signed_by=HUMAN,
              effect="Opens a session per project and serves the command center until it is stopped.", function="factory.center.server.start"),
    _approval("init", "Set up a project", command="init", typed="init", options=("--agent", "--confidentiality"), signed_by=HUMAN,
              effect="Adds the files of the factory to the project and sets its settings on GitHub, each step confirmed.",
              function="factory.application.setup.init"),
    _approval("ship", "Replace the shipped files", command="ship", typed="ship", signed_by=HUMAN,
              effect="Replaces the shipped files of the project on its default branch, each step confirmed.",
              function="factory.application.ship.ship"),
)

BY_ID = {action.id: action for action in CATALOG}
