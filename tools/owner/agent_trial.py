"""Cause, on purpose, the situations the real-run tests of the adapter `claude-code` need.

    python agent_trial.py <trial> <recording key> <owner>/<repository> [--task TASK-0001] [--repo-dir FOLDER]

Every trial dispatches the agent job of the project, so it calls the model with
the access of the project and uses the owner's subscription, except `refused`
and `mismatch`, which never reach the agent. Each prints the run identifier at
the end; the owner gives it to the integration tests in a variable
(tests/integration/test_agent_github.py names them).

    again        start a run, and send a second start once GitHub lists the first (CT-02)
    twice        send two dispatches with the same run identifier at once (CT-03, CT-04)
    mismatch     write a work order that names another access identifier than the repository
                 variable holds, as after a token was replaced between dispatch and start (MP-10)
    job-timeout  a setup margin of zero, so that the time limit of the job ends the run, not the
                 limit of the step; use it with a task whose time limit is one minute (CT-14)
    refused      dispatch on a branch that has no agent workflow, so that GitHub refuses (CT-10)

A run with nothing special is started with run_task.py --adapter claude-code.
The trials write records with the recording key only. None approves, decides
or merges; a blocker a trial leaves behind is closed by the owner with
decide.py. No trial reads, prints or needs a token.
"""

import subprocess
import sys
import threading
import time

import common
import run_task

TRIALS = ("again", "twice", "mismatch", "job-timeout", "refused")
OTHER_ACCESS = "CRED-not-the-access-of-this-repository-999"


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("trial", choices=TRIALS, help="the situation to cause")
    parser.add_argument("key", metavar="RECORDING_KEY", help="path of the recording key of the factory")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("--task", default="TASK-0001", help="the task to run (default: TASK-0001)")
    parser.add_argument("--wait", type=int, default=30, metavar="SECONDS", help="pause between two looks at the run (default: 30)")
    return parser


def dispatching_twice(platform):
    """Make every dispatch of this platform two dispatches, sent at the same moment."""
    once = platform.dispatch

    def twice(inputs):
        barrier, errors = threading.Barrier(2), []

        def send():
            barrier.wait()
            try:
                once(inputs)
            except Exception as exc:                        # reported below; the other dispatch may have worked
                errors.append(exc)

        threads = [threading.Thread(target=send) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if len(errors) == 2:
            raise errors[0]

    platform.dispatch = twice


def trial(name, repo_dir, repository, key, task="TASK-0001", wait=30, out=print, sleep=time.sleep, adapter_options=None):
    """Run one trial to the end of its run. Returns the run identifier, or None if nothing was started."""
    from factory.adapters import NotFound, get_adapter
    from factory.programs import program
    from factory.records_branch import RecordsBranch
    from factory.runs import RunController
    from factory.verification import GhCli

    main = subprocess.run([program("git"), "-C", str(repo_dir), "rev-parse", "refs/heads/main"],
                          capture_output=True, text=True, check=True).stdout.strip()
    records, github = RecordsBranch(repo_dir), GhCli(repository)
    options = dict(repo=repository, working_directory=repo_dir, **(adapter_options or {}))
    margin = {}
    if name == "job-timeout":
        options["setup_margin_minutes"] = 0
        margin = {"setup_margin_minutes": 0}
    if name == "refused":
        options["default_branch"] = "factory-records"
    adapter = get_adapter("claude-code", **options)
    if name == "twice":
        dispatching_twice(adapter.platform)
    credential = (lambda: OTHER_ACCESS) if name == "mismatch" else (lambda: github.variable(run_task.CREDENTIAL_VARIABLE))
    controller = RunController(repo_dir, records, adapter, key, credential=credential,
                               publish_records=lambda: records.push_records("origin", signing_key=key), **margin)

    started = controller.start_task(task, main)
    out(started)
    run_id = getattr(started, "run_id", None)
    if run_id is None:
        return None
    if name == "again":
        for _ in range(20):                                 # until GitHub lists the first run
            if not isinstance(adapter.status(run_id), NotFound):
                break
            sleep(10)
        order = next(r.data for r in records.read_records() if r.kind == "workorder" and r.data["run"] == run_id)
        out(f"second start: {adapter.start(order)}")
    while True:
        step = controller.advance(run_id)
        out(step)
        if not step.action.startswith(run_task.STILL_OPEN):
            break
        sleep(wait)
    records.push_records("origin", signing_key=key)
    out(f"run of the trial {name}: {run_id}")
    return run_id


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    return 0 if trial(args.trial, args.repo_dir, args.repo, args.key, args.task, args.wait) else 1


if __name__ == "__main__":
    sys.exit(main())
