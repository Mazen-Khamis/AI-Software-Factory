"""The background jobs of `factory serve` (C.1d): the long operations of IR-035 answer at once, the core works on.

Eight operations of IR-035 wait for the core for minutes: an intent follows its drafting job, a run its agent, `verify` and
the approval of a plan draft the checks on GitHub. The server answers them with `202 Accepted` and a job as soon as the
process of the core is started, and the page asks `GET /v0/jobs/{job}` until the job has ended. A job lives in the memory of
the server and ends with it: nothing of it is a record. The core's answer is the answer of the job, unchanged, as it would
have been the answer of the route; a refusal of the core is a done job whose answer carries it. A job fails only when the
process of the core could not be started or gave no answer. In a session the watcher of the server starts jobs too (`carry_on`).

One job at a time per run or task: a second request for the same run or task is refused and names the job that runs.
"""

from __future__ import annotations

import re
import secrets
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from factory.center import resources

LONG = ("submitIntent", "answerQuestions", "startRun", "mergeChange", "resumeRun", "verifyRun",   # the operations with a job
        "approvePlanDraft", "continueDraft")
JOB = re.compile(r"JOB-\d{8}T\d{6}Z-[0-9a-f]{6}")
RUNNING, DONE, FAILED = "running", "done", "failed"
NOT_RUN = ("core_not_answered", "job_not_run")  # the codes of an answer that means the core did not run: the job failed


class Busy(Exception):
    """A job runs for this run or task already; the request is refused and names it."""

    def __init__(self, job: str) -> None:
        super().__init__(job)
        self.job = job


@dataclass
class Job:
    """One operation the core works on, or worked on, for the page."""

    job: str
    operation: str
    subject: str                                # the run, or the project and task, the operation acts on: one job each at a time
    started: str
    state: str = RUNNING
    ended: str | None = None
    answer: dict[str, Any] | None = None
    thread: threading.Thread | None = field(default=None, repr=False)

    def data(self) -> dict[str, Any]:
        """The data of the resource `job`."""
        return {"job": self.job, "operation": self.operation, "state": self.state, "started": self.started, "ended": self.ended,
                "answer": self.answer}


class Jobs:
    """The jobs of one server, by their identifier; one per run or task at a time."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def start(self, operation: str, subject: str, work: Callable[[], dict[str, Any]]) -> Job:
        """Starts `work` in a thread of its own and returns its job at once. Raises Busy while a job runs for `subject`."""
        with self._lock:
            running = next((job for job in self._jobs.values() if job.subject == subject and job.state == RUNNING), None)
            if running:
                raise Busy(running.job)
            job = Job(new_id(), operation, subject, resources.now())
            self._jobs[job.job] = job
            job.thread = threading.Thread(target=self._run, args=(job, work), name=job.job, daemon=True)
            job.thread.start()
        return job

    def get(self, job: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job)

    def last_ended(self, subject: str) -> str | None:
        """The newest job for the subject that has ended."""
        with self._lock:
            return next((job.job for job in reversed(self._jobs.values()) if job.subject == subject and job.state != RUNNING), None)

    def running(self) -> list[Job]:
        with self._lock:
            return [job for job in self._jobs.values() if job.state == RUNNING]

    def refused(self) -> list[Job]:
        """The last job of each run or task, where it ended without doing its work (issue #173)."""
        with self._lock:
            last = {job.subject: job for job in self._jobs.values()}
        return [job for job in last.values() if job.answer and job.answer["outcome"] not in resources.ANSWERED]

    def _run(self, job: Job, work: Callable[[], dict[str, Any]]) -> None:
        try:
            answer = work()
        except Exception as exc:                # noqa: BLE001 - whatever kept the core from running is the answer of the job
            answer = resources.failure("action", "environment", "job_not_run", f"the process of the core could not be started: {exc}",
                                       {"command": "factory doctor"}, "live")
        code = (answer.get("error") or {}).get("code")
        with self._lock:
            job.answer, job.ended = answer, resources.now()
            job.state = FAILED if code in NOT_RUN else DONE


def subject_of(folder: Path, *, run: str | None = None, task: str | None = None) -> str:
    """What a job acts on, for a click, for the watcher and for the rows of the page: the run, or the task in its project."""
    return run or f"{folder}/{task}"


def new_id() -> str:
    return f"JOB-{resources.now().replace('-', '').replace(':', '')}-{secrets.token_hex(3)}"


def accepted(job: Job) -> dict[str, str]:
    """The body of the answer `202 Accepted`: the job and where to ask for it, nothing else."""
    return {"job": job.job, "resource": f"/v0/jobs/{job.job}"}


def answer(job: Job, source: str) -> dict[str, Any]:
    """The envelope of the resource `job`: what the server knows of the job, with the core's answer once it has ended."""
    waiting = {"outcome": "done", "next": {"action": f"ask /v0/jobs/{job.job} again until the job has ended"}, "error": None}
    ended = {"outcome": "done", "next": None, "error": None}
    made = resources.envelope("job", waiting if job.state == RUNNING else ended, job.data())
    made["derived"]["source"] = source
    return made


def unknown(job: str, source: str) -> dict[str, Any]:
    return resources.failure("job", "usage", "job_unknown", f"this server knows no job {job}: jobs live in the memory of the server "
                             "and end with it", {"action": "open the overview"}, source)
