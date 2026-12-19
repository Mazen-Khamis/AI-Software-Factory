"""The console script `factory`: arguments, exit codes and the JSON form (command-line.md, sections 4 and 5).

Every subcommand ends the same way: one of the exit codes of section 5, one
line "Next:", and with --json exactly one JSON object on standard output.
"""

from __future__ import annotations

import argparse
import json
import sys

from factory.adapters import adapter_names
from factory.cli import commands
from factory.application import config
from factory.cli.errors import EXIT_CODES
from factory.application.errors import CommandError, Environment, PlatformProblem, Refused, Usage, action, command
from factory.cli.output import Output, scrubbed

SCHEMA = "factory/cli/1"

DESCRIPTION = """The command line of the AI Software Factory.

  factory doctor                          check the environment and the project
  factory init [--dry-run]                set up a clone as a project: the plan, then the missing files (RC-010)
  factory inbox                           everything that waits for you
  factory status [--all]                  the table of runs
  factory chain REQ-…                     the chain of a requirement, as a tree
  factory overview                        the state of the project, with a traffic light
  factory portfolio                       every registered project in one answer, with one inbox (RC-012)
  factory workflow [TASK]                 the stages of each task, with their state and the next command
  factory graph                           the graph of the code, read from a file of Graphify
  factory intent TASK-… "…"               draft a task from your intent with the drafting agent (recording key; RC-013)
  factory approve task TASK-… [--from draft/TASK-…]  approve the states of a task; with --from, merge its draft first (human key)
  factory run TASK-… [--no-wait]          start a task and follow its run       (recording key)
  factory resume RUN-…                    follow a run again                    (recording key)
  factory verify RUN-…                    follow the verification of a run      (recording key)
  factory approve change RUN-… [--session] approve the change of a run          (human key, or the session key)
  factory session open|status|close       a session whose own key approves changes for at most four hours (proposal)
  factory reject RUN-… --reason "…" [--session]  reject the change of a run     (human key, or the session key)
  factory decide BLK-… retry --note "…"   decide a blocker                      (human key)
  factory merge RUN-…                     merge an approved change              (recording key)
  factory merge owner owner/…             merge a change of the owner
  factory shipped --before … --factory …  the check after replacing shipped files
  factory use                             use per access and model
  factory serve [--mock]                  the command center on 127.0.0.1, read-only (proposal)
  factory export --public FOLDER          a static snapshot of the command center of an open project
  factory projects add|list|remove        the registry of your projects: paths of local clones (RC-012)

The project is the current folder unless --project names another. A run or a
blocker may be named by the last six characters of its identifier. A key is
only ever a path: --human-key and --recording-key, or the variables
FACTORY_HUMAN_KEY and FACTORY_RECORDING_KEY, or the file .factory/config.toml
in your home folder. Exit codes: 0 done, 1 refused or blocked, 2 wrong use,
3 environment, 4 platform, 130 interrupted.
"""


# What lifts a stop for which the subcommand itself named nothing.
NEXT_AFTER = {
    "refused": lambda label: action("lift what the refusal names, then run the same command again"),
    "usage": lambda label: command(f"factory {label} --help" if label else "factory --help"),
    "environment": lambda label: command("factory doctor"),
    "platform": lambda label: action("try the same command again; it repeats nothing that was done"),
}
HUMAN_KEY_COMMANDS = ("approve task", "approve change", "reject", "decide", "session open")
NOT_SIGNED = "the commit could not be signed"          # how the records branch starts its refusal of a signature


class Parser(argparse.ArgumentParser):
    """A parser that reports wrong use as every other error is reported, instead of ending the process."""

    def error(self, message: str):
        raise Usage("wrong_use", f"{message}\n{self.format_usage().strip()}", command(f"{self.prog} --help"))


def _commit(text: str) -> str:
    import re
    if not re.fullmatch(r"[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a full commit identifier (40 hexadecimal digits)")
    return text


def _seconds(text: str) -> float:
    try:
        number = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number of seconds") from None
    if number < 0:
        raise argparse.ArgumentTypeError("the pause cannot be negative")
    return number


def build_parser() -> Parser:
    shared = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    group = shared.add_argument_group("options of every subcommand")
    group.add_argument("--project", metavar="FOLDER", help="the local clone of the project (default: FACTORY_PROJECT, then the current folder if it is "
                                                                 "a project of the factory, then the configuration file)")
    group.add_argument("--repo", metavar="OWNER/NAME", help="the repository on GitHub (default: read from the remote origin of the project)")
    group.add_argument("--human-key", metavar="PATH", dest="human_key", help="path of your human key (default: FACTORY_HUMAN_KEY)")
    group.add_argument("--recording-key", metavar="PATH", dest="recording_key",
                       help="path of the recording key of the factory (default: FACTORY_RECORDING_KEY)")
    group.add_argument("--gh", metavar="PATH", help="the command line of GitHub (default: FACTORY_GH, or gh on the PATH)")
    group.add_argument("--json", action="store_true", dest="json", help="one JSON object on standard output; progress on standard error")
    group.add_argument("--plain", action="store_true", help="no colour, no frames, no spinner")

    parser = Parser(prog="factory", description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter,
                    parents=[shared])
    subs = parser.add_subparsers(dest="command", metavar="SUBCOMMAND", required=True)

    def add(name: str, function, text: str, into=subs, label: str | None = None) -> Parser:
        made = into.add_parser(name, parents=[shared], help=text, description=text,
                               formatter_class=argparse.RawDescriptionHelpFormatter)
        made.set_defaults(function=function, label=label or name)
        return made

    poll = dict(type=_seconds, default=30, metavar="SECONDS", help="pause between two looks at the run (default: 30)")

    add("doctor", commands.doctor, "Check the environment and the project, one line per check. Reads only.")
    made = add("init", commands.init, "Set up the clone of a repository on GitHub as a project of the factory (RC-010): "
               "a plan of every step of github-and-ci.md 7 and 8, then each open step after your confirmation: the missing "
               "files of the factory, their commit signed with the human key (ssh-keygen asks the passphrase), the push, the "
               "records branch, and every setting of GitHub through your gh login, each change shown before it is sent and "
               "read back afterwards. A file that exists is never replaced, a setting never lowered. The project is this "
               "folder unless --project names another; the configuration file is not asked. Runs only from a clean checkout "
               "of main of the factory (ADR-0014), except --dry-run, which reads only.")
    made.set_defaults(project_from_file=False)
    made.add_argument("--dry-run", action="store_true", default=False, dest="dry_run",
                      help="show the plan as text or --json and change nothing, locally or on GitHub")
    made.add_argument("--agent", default=None, choices=adapter_names(), help="the adapter of a new project, for its frame")
    made.add_argument("--confidentiality", default="open", choices=("open", "restricted"),
                      help="the level of a new project, for its frame (default: open)")
    add("inbox", commands.inbox, "Everything that waits for you, each with its reason and the command that resolves it. "
                                 "Reads the local clone only; fetch first.")
    made = add("status", commands.status, "The table of runs: what the records and GitHub say about each. Reads only.")
    made.add_argument("--all", action="store_true", default=False, help="every run, not only the latest")
    made = add("chain", commands.chain, "The chain of a requirement as a tree: requirement, tasks, approved states, work orders "
                                        "and runs, evidence, approval of the change, merge commit. Reads the local clone only.")
    made.add_argument("requirement", metavar="REQ-…", help="identifier of the requirement")

    made = add("intent", commands.intent, "Draft a task that does not exist yet from your intent: the drafting agent asks its "
                                          "questions, you answer, it writes the requirement, the task and the acceptance tests on a "
                                          "branch draft/TASK-…; nothing is in force before approve task --from (RC-013). Recording key.")
    made.add_argument("task", metavar="TASK-…", help="the task to draft")
    made.add_argument("text", nargs="?", default=None, metavar="TEXT", help="your intent, as you would say it to a colleague")
    made.add_argument("--file", default=None, metavar="FILE", help="read the intent from this file instead")
    made.add_argument("--answers", default=None, metavar="FILE", help="your answers to the questions of the drafting agent, verbatim")
    made.add_argument("--reject", action="store_true", default=False, help="reject the draft; the agent drafts again with your reason")
    made.add_argument("--reason", default=None, help="why you reject the draft")
    made.add_argument("--model", default=None, metavar="MODEL",
                      help="the model of the drafting agent; without it, the model the adapter of the project drafts with")
    made.add_argument("--poll", **poll)

    approve = subs.add_parser("approve", help="approve the states of a task, a plan of several tasks, or the change of a run (human key)",
                              description="Approve with the human key. What is signed is shown before the passphrase is asked.")
    kinds = approve.add_subparsers(dest="what", metavar="task|plan|change", required=True)
    made = add("task", commands.approve_task, "Approve the current states of a task: frame, requirement, task and tests "
                                              "as they are on main. Human key.", into=kinds, label="approve task")
    made.add_argument("task", metavar="TASK-…", help="the task whose states are approved")
    made.add_argument("--note", default=None, help="a note for the approval record")
    made.add_argument("--from", dest="from_draft", default=None, metavar="draft/TASK-…",
                      help="first merge this draft of the task as a change of the owner, then approve its states: one "
                           "approval for the requirement, the task and its tests (RC-013)")
    made.add_argument("--poll", **poll)
    made.add_argument("--again", action="store_true", default=False,
                      help="write a new approval of the current states even if one exists: your decision for another "
                           "attempt of the task, for example another pass of the walking skeleton")
    made = add("plan", commands.approve_plan, "Approve a plan of several tasks with one signature: the frame, the plan and the "
                                             "requirement, the task and the tests of every task as they are on main (RC-015, "
                                             "proposal). Human key.", into=kinds, label="approve plan")
    made.add_argument("plan", metavar="PLN-…", help="the plan whose tasks are approved")
    made.add_argument("--note", default=None, help="a note for the approval record")
    made.add_argument("--from", dest="from_draft", default=None, metavar="draft/TASK-…",
                      help="first merge this draft, which holds the plan and its tasks, as a change of the owner, then approve the plan")
    made.add_argument("--poll", **poll)
    made = add("change", commands.approve_change_command, "Approve the change of a run: the head of its pull request, with "
                                                          "its latest passed evidence. Human key.", into=kinds, label="approve change")
    made.add_argument("run", metavar="RUN-…", help="the run, or the last six characters of its identifier")
    made.add_argument("--note", default=None, help="a note for the approval record")
    made.add_argument("--session", action="store_true", default=False,
                      help="sign with the key of an open session only, never with the human key; refused without a session. "
                           "What the command center sends after a confirmed click (proposal)")

    plan = subs.add_parser("plan", help="a plan of several tasks, approved once and run within its budget (RC-015, proposal)",
                           description="A plan (plans/PLN-….yaml on main) names its tasks in order, the correction attempts it allows "
                                       "and its budget; one approval covers every task (ADR-0019, proposed).")
    kinds = plan.add_subparsers(dest="what", metavar="list|status|run|pause|resume", required=True)
    add("list", commands.plan_list, "Every plan of the project with its tasks, the chain of attempts under each, the grade of "
                                    "every approval and the budget used; what the command center shows. Reads only.",
        into=kinds, label="plan list")
    made = add("status", commands.plan_status, "The tasks of a plan with their state and attempts, and the budget used. Reads only.",
               into=kinds, label="plan status")
    made.add_argument("plan", metavar="PLN-…", help="the plan")
    made = add("run", commands.plan_run, "Work the plan off: start its tasks in order (side by side only where their allowed "
                                         "paths do not overlap), follow their runs and verifications, start the correction "
                                         "attempts the plan allows, and stop at a pause, at the budget and at every blocker. "
                                         "Merges nothing. Recording key.", into=kinds, label="plan run")
    made.add_argument("plan", metavar="PLN-…", help="the plan")
    made.add_argument("--poll", **poll)
    made = add("pause", commands.plan_pause, "Pause the plan: nothing of it starts or merges until it is resumed. A record with "
                                             "the recording key, at the word of a person at the terminal.", into=kinds, label="plan pause")
    made.add_argument("plan", metavar="PLN-…", help="the plan")
    made.add_argument("--reason", required=True, help="why the plan pauses; it is written into the record")
    made = add("resume", commands.plan_resume, "Resume a paused plan: its tasks may start and merge again. A record with the "
                                               "recording key, at the word of a person at the terminal.", into=kinds, label="plan resume")
    made.add_argument("plan", metavar="PLN-…", help="the plan")
    made.add_argument("--reason", default=None, help="why the plan goes on (default: resumed by the owner)")

    session = subs.add_parser("session", help="a session: a key of its own approves changes without the passphrase (proposal)",
                              description="A session of at most four hours and ten approvals of changes, under the signed policy of "
                                          "the project (ADR-0013, RC-005). Its key lies in the state folder "
                                          "of the factory and is deleted at the close.")
    kinds = session.add_subparsers(dest="what", metavar="open|status|close", required=True)
    made = add("open", commands.session_open, "Open a session: make its key and write its grant. Human key, once. With --plan the "
                                             "core approves routine changes of that plan by itself (grade 1), if the policy "
                                             "allows plan-change for it.", into=kinds, label="session open")
    made.add_argument("--plan", action="append", metavar="PLN-…", help="a plan the session covers; repeat for several")
    add("status", commands.session_status, "Whether a session is open, until when and how many approvals are left. Reads only.",
        into=kinds, label="session status")
    add("close", commands.session_close, "Write the end record of the session and delete its key.", into=kinds, label="session close")

    made = add("run", commands.run, "Write the work order of a task, start its agent once and follow the run to its evidence or "
                                    "blocker. Recording key.")
    made.add_argument("task", metavar="TASK-…", help="the task to run")
    made.add_argument("--no-wait", action="store_true", default=False, dest="no_wait",
                      help="return after the dispatch, with the command that follows the run")
    made.add_argument("--poll", **poll)
    for name, function, text in (
            ("resume", commands.resume, "Follow a run that was started and not followed to its end, in whatever phase it is, "
                                        "to its evidence or blocker. Dispatches nothing. Recording key."),
            ("verify", commands.verify, "Follow the verification of a completed run to its evidence: resume, limited to the "
                                        "verification phase. Recording key.")):
        made = add(name, function, text)
        made.add_argument("run", metavar="RUN-…", help="the run, or the last six characters of its identifier")
        made.add_argument("--poll", **poll)

    made = add("reject", commands.reject, "Reject the change of a run, with your reason, and close its pull request. "
                                          "A rejection is not taken back. Human key, or the session key.")
    made.add_argument("run", metavar="RUN-…", help="the run, or the last six characters of its identifier")
    made.add_argument("--reason", default=None, help="why you reject the change")
    made.add_argument("--session", action="store_true", default=False,
                      help="sign with the key of an open session only, never with the human key; refused without a session. "
                           "What the command center sends after a confirmed click (proposal)")
    made = add("decide", commands.decide, "Decide a blocker: retry allows a new start of the task, abandon allows one only "
                                          "after a new approval of its states. Human key.")
    made.add_argument("blocker", metavar="BLK-…", help="the blocker, or the last six characters of its identifier")
    made.add_argument("decision", choices=commands.DECISIONS, help="the decision")
    made.add_argument("--note", required=True, help="why you decide so; it is the reason of the decision record")
    made = add("merge", commands.merge, "Merge the approved change of a run, only if every condition of the factory holds "
                                        "(recording key). With `owner`: merge the pull request of an owner branch (ADR-0009).")
    made.add_argument("target", nargs="+", metavar="RUN-… | owner owner/TOPIC", help="the run, or the word owner and the owner branch")
    made = add("shipped", commands.shipped, "The check after shipped files were replaced by hand (ADR-0008, point 5). Reads only.")
    made.add_argument("--before", required=True, type=_commit, metavar="COMMIT",
                      help="the head of the default branch of the project before the exception")
    made.add_argument("--factory", required=True, type=_commit, metavar="COMMIT",
                      help="the merged commit of the factory repository the files were taken from")
    made.add_argument("--factory-repo", default=None, dest="factory_repo", metavar="FOLDER",
                      help="the local clone of the factory repository (default: the one this command is installed from)")
    add("overview", commands.overview, "The state of the project in one answer: requirements and tasks, the latest runs, "
                                       "what waits, and a traffic light with its reason. Reads the local clone only.")
    add("portfolio", commands.portfolio, "Every registered project in one answer: traffic light, what waits, blockers, session, "
                                          "the last result of doctor and init, and one inbox across projects. Local clones only, "
                                          "never GitHub (RC-012). Reads only.")
    made = add("workflow", commands.workflow, "The stages of the work on each task, from its requirement to its merge: the state "
               "of each stage, the records it was derived from and the next command. Reads the local clone only.")
    made.add_argument("task", nargs="?", metavar="TASK", help="show the stages of this task only")
    add("graph", commands.graph, "The graph of the code, read from the file graphify-out/graph.json that Graphify wrote into the "
                                 "project folder with --code-only. The factory never runs that tool. Reads only.")
    add("use", commands.use, "Use per access and model, from the run records: reported tokens, estimated cost, runs without "
                             "reported usage counted as unknown. Reads the local clone only.")
    add("roles", commands.roles_catalog, "The catalog of roles of a project agent team (RC-016, ADR-0020, proposed): purpose, what "
                                         "each reads and writes and never sees, when the rules select it, and the model the "
                                         "configuration names for it. Reads nothing of a project.")
    made = add("export", commands.export, "Write a static, read-only snapshot of the command center, without commands, into a "
                                          "folder that can be hosted anywhere. Only for a project whose confidentiality is open.")
    made.add_argument("--public", required=True, metavar="FOLDER", help="the folder to write; empty, new, or written by an export before")
    made = add("serve", commands.serve, "The command center on http://127.0.0.1, read-only, until Ctrl+C. It never signs, "
                                        "never writes a record and never calls GitHub.")
    made.add_argument("--mock", action="store_true", default=False, help="serve the fixtures of the contract instead of the project")
    made.add_argument("--port", type=int, default=8787, metavar="PORT", help="the port on 127.0.0.1 (default: 8787)")

    gm = subs.add_parser("gm", help="the General Manager: proposals across every registered project, read-only (RC-017, ADR-0021, proposal)",
                         description="The General Manager reads the portfolio of every registered project and proposes what to do "
                                     "first, with the reason and the command you would run. It decides, signs, starts and merges "
                                     "nothing; it holds no key; its only writes are its own files beside the configuration file.")
    kinds = gm.add_subparsers(dest="what", metavar="run|proposals|dismiss", required=True)
    made = add("run", commands.gm_run, "One run: read the portfolio of the registered projects (local clones only), ask the "
                                      "General Manager's own model to rank and explain what the core found, write the proposals. "
                                      "Needs [roles.general-manager] in the configuration file. Reads the projects only.",
               into=kinds, label="gm run")
    made.add_argument("--schedule", action="store_true", default=False,
                      help="print the line for the task scheduler of this machine and run nothing")
    made = add("proposals", commands.gm_proposals, "The open proposals, ranked, each with its fact, reason, links and the prepared "
                                                  "command as text. Reads only.", into=kinds, label="gm proposals")
    made.add_argument("--all", action="store_true", default=False, help="dismissed proposals too")
    made = add("dismiss", commands.gm_dismiss, "Mark one proposal dismissed. Nothing else changes; nothing is acted on.",
               into=kinds, label="gm dismiss")
    made.add_argument("proposal", metavar="PRP-…", help="the proposal, or the last six characters of its identifier")

    projects = subs.add_parser("projects", help="the registry of your projects: paths of local clones in your state (RC-012)",
                               description="The registry of your projects, %USERPROFILE%\\.factory\\projects.toml: the paths of "
                                           "local clones and nothing else. factory portfolio and factory serve read it. "
                                           "Nothing here changes a clone or anything on GitHub.")
    kinds = projects.add_subparsers(dest="what", metavar="add|list|remove", required=True)
    made = add("add", commands.projects_add, "Register a local clone: a project the local part of factory doctor accepts, "
                                             "not the clone of the factory, with an identifier no registered project has.",
               into=kinds, label="projects add")
    made.add_argument("folder", metavar="FOLDER", help="the local clone of the project")
    add("list", commands.projects_list, "Every registered project with what its clone says now. Reads only.", into=kinds,
        label="projects list")
    made = add("remove", commands.projects_remove, "Forget a registered project. Nothing on disk or on GitHub is deleted.",
               into=kinds, label="projects remove")
    made.add_argument("project", metavar="ID|FOLDER", help="the identifier of the project, or its folder")
    return parser


def _translate(exc: Exception) -> CommandError:
    """An error of the core as an error of the command line, with the exit code of its kind."""
    from factory.adapters import UnknownAdapter
    from factory.merge import ChangeRefused
    from factory.merge_rule import GitHubError
    from factory.records import RecordError
    from factory.records_branch import PushFailed, RecordsInvalid, WriteRefused
    from factory.status import ArtifactError, ProjectRefused

    text = str(exc)
    if isinstance(exc, CommandError):
        return exc
    if isinstance(exc, (GitHubError, ConnectionError)):
        if "could not be run: FileNotFoundError" in text or "could not be run: PermissionError" in text:
            return Environment("tool_missing", f"the command line of GitHub cannot be run: {text}",
                               action("install gh 2.102.0 or later, or name it with --gh or FACTORY_GH"))
        return PlatformProblem("github_error", f"GitHub did not answer as expected: {text}",
                               action("try the same command again; it repeats nothing that was done"))
    if isinstance(exc, PushFailed):
        return PlatformProblem("push_failed", f"the records branch could not be pushed: {text}",
                               action("try the same command again; what is written locally is pushed then"))
    if isinstance(exc, RecordsInvalid):
        return Refused("records_invalid", f"the records branch is not valid: {text}",
                       action("nothing is written until the records branch is valid again: look at the commit the refusal "
                              "names, and bring the local branch back to the one of the remote"))
    if isinstance(exc, WriteRefused):
        if text.startswith(NOT_SIGNED):
            return Refused("signature_failed", f"the record was not signed, and nothing was written: {text}")
        return Refused("write_refused", f"the record was not written: {text}",
                       action("correct what the refusal names (the key, its role, or the record), then run the same command again"))
    if isinstance(exc, RecordError):
        return Refused("record_invalid", f"a record does not conform to its format: {text}",
                       action("correct the file the refusal names, then run the same command again"))
    if isinstance(exc, ArtifactError):
        return Refused("artifact_invalid", f"an artifact of the project is missing or does not conform: {text}",
                       action("correct the file the refusal names on the default branch of the project (an owner change), "
                              "then run the same command again"))
    if isinstance(exc, ProjectRefused):
        return Refused("project_refused", text, action("the factory does not work on this project as its frame is; "
                                                       "the frame is changed by an owner change"))
    if isinstance(exc, ChangeRefused):
        return Refused("change_refused", text, command("factory status"))
    if isinstance(exc, UnknownAdapter):
        return Refused("adapter_unknown", text, action("name an adapter the factory knows in .factory/frame.yaml (an owner change)"))
    if isinstance(exc, FileNotFoundError):
        return Environment("tool_missing", f"a tool the factory needs cannot be run: {exc.filename or text}",
                           command("factory doctor"))
    return Environment("unexpected_error", f"the command ended with an error it does not know: {type(exc).__name__}: {text}",
                       command("factory doctor"))


def _after_a_failed_signature(session, label: str) -> dict[str, str]:
    """What lifts a refused signature: the same command again, and how the key is checked by itself."""
    key = session.config.human_key if label in HUMAN_KEY_COMMANDS else session.config.recording_key
    return action(f'run the same command again and type the passphrase of the key {key}; nothing was written. '
                  f'To check the key and its passphrase by themselves, in this window: ssh-keygen -y -f "{key}"')


def main(argv: list[str] | None = None) -> int:
    """Run one subcommand. Returns the exit code of section 5."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    out = Output(json_mode="--json" in arguments, plain="--plain" in arguments)
    code, made = answer(arguments, out)
    if out.json_mode:
        print(json.dumps(made), file=out.stdout, flush=True)
    return code


def answer(arguments: list[str], out: Output) -> tuple[int, dict]:
    """Run one subcommand and return its exit code and the JSON object of section 5. Writes what a person reads to `out`."""
    label, session, spans_registry = "", None, False
    try:
        try:
            args = build_parser().parse_args(arguments)
            label = args.label
            session = commands.Session(config.load(args), out, reading=label in commands.READING)
            spans_registry = commands.spans_registry(label, session.config, args)
            # the first line of every output: which project, and why; or that the call spans the registry
            out.show(commands.registry_line() if spans_registry else session.config.project_line())
            result = args.function(session, args)
        except KeyboardInterrupt:
            result = commands.interrupted(session) if session is not None else commands.Result(
                "interrupted", {}, command("factory inbox"), {"code": "interrupted", "text": "interrupted. No record is half written."})
        except SystemExit:                                 # --help: argparse has written the text
            raise
        except Exception as exc:
            error = _translate(exc)
            result = commands.Result(error.outcome, error.data or {}, error.next, {"code": error.code, "text": error.text})
            if error.code == "signature_failed" and session is not None:
                result.next = _after_a_failed_signature(session, label)
    except KeyboardInterrupt:                              # a second Ctrl+C while the first is answered
        result = commands.Result("interrupted", {}, command("factory inbox"), {"code": "interrupted", "text": "interrupted."})

    if result.next is None and result.outcome in NEXT_AFTER:
        result.next = NEXT_AFTER[result.outcome](label)
    if result.error and result.outcome not in ("done", "nothing_to_do"):
        # Wrong use, the environment and the platform are reported on standard error. A refusal of the
        # factory and what exists after an interruption are the answer of the command.
        apart = result.outcome in ("usage", "environment", "platform")
        text = result.error["text"]
        if result.outcome == "refused":
            text = f"REFUSED ({result.error['code']}): {text}"
        elif apart:
            text = f"{result.outcome}: {text}"
        if not (result.outcome == "refused" and result.data.get("steps")):     # a run that reached its blocker has said so
            out.error(text, own_channel=apart)
    out.next(result.next)
    data = result.data
    if spans_registry:                                     # in the JSON object the project is a field of the data
        data = {"project": {"registry": str(commands.registry.registry_file())}, **data}
    elif session is not None:
        data = {"project": {"folder": session.config.project_folder(), "source": session.config.project_source}, **data}
    return EXIT_CODES[result.outcome], scrubbed({"schema": SCHEMA, "command": label, "outcome": result.outcome, "data": data,
                                                 "next": result.next, "error": result.error})


if __name__ == "__main__":
    sys.exit(main())
