"""What only the running server knows, put to the rows of its answers (issue #149; W5, W7, W8): the job of this server that
works on a run or a task, how its last one was refused (issue #173), and what GitHub said of the run last.

The answer of the adapter is kept until a branch moves, and both change without a branch: so they are added to a copy, at
every request. Nothing here is a record, and an export, which has no server, never holds it.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from factory.draft import branch_of
from factory.application import drafts, next_steps, views
from factory.center import github_watch, jobs, plans_service, resources

OF_A_RUN = ("mergeChange", "resumeRun", "verifyRun")                                       # refused while a job runs for the run
OF_A_TASK = ("submitIntent", "answerQuestions", "continueDraft", "startRun", "approvePlanDraft")       # and for the task
BESIDE_A_PLAN = ("startRun", "resumeRun", "verifyRun")          # the core refuses them while `plan run` works on the project
NOT_WORKED_ON = (next_steps.NOTHING_LEFT, next_steps.SUPERSEDED, next_steps.ABANDONED, next_steps.WAITS_FOR_TASK)


class LiveRows:
    """The jobs, the plans and the look at GitHub of one server."""

    def __init__(self, running: jobs.Jobs, plans: plans_service.PlanService | None, github: github_watch.GitHubWatches | None) -> None:
        self._jobs, self._plans, self._github = running, plans, github

    def state(self) -> str:
        """What the event stream compares beside the branches: a job that began or ended, a plan likewise, news from GitHub."""
        return repr(([job.job for job in self._jobs.running()], [job.job for job in self._jobs.refused()],
                     self._plans.all_running() if self._plans else [])) + (
            self._github.state() if self._github else "")

    def added(self, adapter, answer: dict[str, Any]) -> dict[str, Any]:
        """The answer with the live fields of its rows; any other answer unchanged."""
        add = {"project": self._project, "workflow": self._workflow, "inbox": self._inbox, "draft": self._draft}.get(answer["resource"])
        if add is None or adapter.source == "mock" or answer["outcome"] not in resources.ANSWERED:
            return answer
        return {**answer, "data": add(adapter, answer["data"])}

    def _project(self, adapter, data: dict[str, Any]) -> dict[str, Any]:
        rows = self._of(adapter, data["project"]["id"])
        return {**data, "runs": [rows.run(row) for row in data["runs"]],
                "requirements": [{**one, "tasks": [rows.task(task, [task["latest_run"]]) for task in one["tasks"]]}
                                 for one in data["requirements"]]}

    def _workflow(self, adapter, data: dict[str, Any]) -> dict[str, Any]:
        rows = self._of(adapter, data["project"]["id"])
        return {**data, "requirements": [
            {**one, "tasks": [{**rows.task(task, [run["run"] for run in task["runs"]]), "runs": [rows.run(run) for run in task["runs"]]}
                              for task in one["tasks"]]} for one in data["requirements"]]}

    def _inbox(self, adapter, data: dict[str, Any]) -> dict[str, Any]:
        of = {name: self._of(adapter, name) for name in {item["project"] for item in data["items"]}}
        return {**data, "items": [{**item, "job": of[item["project"]].item(item),
                                    "refusal": of[item["project"]].refusal(item["run"], item["task"], latest=item["run"], is_draft=item["kind"] in drafts.WAITS)}
                                   for item in data["items"]]}

    def _draft(self, adapter, data: dict[str, Any]) -> dict[str, Any]:
        rows = self._of(adapter, data["project"]["id"])
        return {**data, "job": rows.of_task(data["task"]), "refusal": None if data["state"] == "approved" else rows.refusal(task=data["task"], is_draft=True)}

    def _of(self, adapter, project: str) -> _Rows:
        folder = adapter.locate("project", project=project).project
        return _Rows(folder, {job.subject: job for job in self._jobs.running()}, {job.subject: job for job in self._jobs.refused()},
                     self._plans.running(folder) if self._plans else None, self._github.of(folder) if self._github else None)


class _Rows:
    """The rows of one project at one request."""

    def __init__(self, folder: Path, running: dict[str, jobs.Job], refused: dict[str, jobs.Job], plan: str | None,
                 github: github_watch.GitHubWatch | None) -> None:
        self._folder, self._running, self._refused, self._plan, self._github = folder, running, refused, plan, github

    def run(self, row: dict[str, Any]) -> dict[str, Any]:
        """A run with its job and, while it is not over, what GitHub says of it."""
        made = {**row, "job": self._of_run(row["run"]) or self._of_plan(row), "refusal": None}
        if row["next"]["code"] in NOT_WORKED_ON or row["outcome"] in ("failed", "interrupted"):
            return made
        made["refusal"] = self.refusal(row["run"])
        said = self._github.of_run(row["run"]) if self._github else github_watch.NOT_ASKED
        job = said["agent_job"] or row["agent_job"]
        if job["state"] == "unknown" and said["text"]:
            job = {**job, "text": said["text"]}
        return {**made, "agent_job": job, "github": {key: value for key, value in said.items() if key != "agent_job"}}

    def task(self, row: dict[str, Any], runs: list[str | None]) -> dict[str, Any]:
        of_runs = (self._of_run(run) for run in reversed(runs) if run)
        return {**row, "job": self.of_task(row["id"]) or next(filter(None, of_runs), None) or self._of_plan(row),
                "refusal": None if row["next"]["code"] in NOT_WORKED_ON else self.refusal(task=row["id"], latest=row["latest_run"] if "latest_run" in row else next(reversed(runs), None))}

    def refusal(self, run: str | None = None, task: str | None = None, *, latest: str | None = None, is_draft: bool = False) -> dict[str, Any] | None:
        """How the last job for the run, else for the task, was refused: the reason and the next step of the core, unchanged. None
        once the task moved on without this server: `latest` is its latest run, and `is_draft` says that it is a draft still."""
        subjects = [jobs.subject_of(self._folder, run=run)] * bool(run) + [jobs.subject_of(self._folder, task=task)] * bool(task)
        job = next((self._refused[subject] for subject in subjects if subject in self._refused), None)
        if job is None or task and job.subject == jobs.subject_of(self._folder, task=task) and self._is_over(job, task, latest, is_draft):
            return None
        return {"job": job.job, "operation": job.operation, "ended": job.ended, **{key: job.answer[key] for key in ("outcome", "error", "next")}}

    def _is_over(self, job: jobs.Job, task: str, latest: str | None, is_draft: bool) -> bool:
        """What was refused of the task is behind it: a start, once a later run exists; a step of its draft, once the draft is
        approved or its branch has a later commit."""
        if job.operation == "startRun":
            return latest is not None and latest.split("-")[1] > job.ended.replace("-", "").replace(":", "")
        head = views._git(self._folder, "log", "-1", "--format=%ct", f"refs/heads/{branch_of(task)}", "--").stdout.strip()
        return not is_draft or bool(head) and int(head) > datetime.fromisoformat(job.ended).timestamp()

    def item(self, item: dict[str, Any]) -> dict[str, Any] | None:
        """The job of an item of the inbox: of its run, else of its task, else the process of its plan."""
        return ((item["run"] and self._of_run(item["run"])) or (item["task"] and self.of_task(item["task"]))
                or (self._of_the_plan() if self._plan and item.get("plan") == self._plan else None))

    def of_task(self, task: str) -> dict[str, Any] | None:
        return _job(self._running.get(jobs.subject_of(self._folder, task=task)), OF_A_TASK)

    def _of_run(self, run: str) -> dict[str, Any] | None:
        return _job(self._running.get(jobs.subject_of(self._folder, run=run)), OF_A_RUN)

    def _of_plan(self, row: dict[str, Any]) -> dict[str, Any] | None:
        """The process of `plan run`, for a run or task of that plan with work left."""
        if self._plan is None or row["plan"] != self._plan or row["next"]["code"] in NOT_WORKED_ON:
            return None
        return self._of_the_plan()

    def _of_the_plan(self) -> dict[str, Any]:
        return {"job": None, "operation": "startPlan", "started": None, "plan": self._plan, "blocks": list(BESIDE_A_PLAN)}


def _job(job: jobs.Job | None, blocks: tuple[str, ...]) -> dict[str, Any] | None:
    """A running job as a row shows it, with the operations the server refuses (`job_running`) while it runs."""
    return job and {"job": job.job, "operation": job.operation, "started": job.started, "plan": None, "blocks": list(blocks)}
