"""The role adapter `test`: prepared answers, no model, no network (ADR-0020, AT-11)."""

from __future__ import annotations

from factory.adapters.base import Clock
from factory.role_runs import CHANGES_REQUESTED, NO_PATH, Answer, Finding, Request, RoleAdapter, changed_paths


class ScriptedRoleAdapter(RoleAdapter):
    """Answers every request with the verdict and the findings it was prepared with, and remembers what it was asked.

    `next` holds answers for the next requests, each a verdict and findings, used up in order; `changes_requested` without
    findings gets one blocking finding on the first path of the diff.
    """

    def __init__(self, clock: Clock | None = None, *, verdict: str = "ok", findings: tuple[Finding, ...] = (),
                 model_reported: str = "test-reviewer", minutes: float = 0.5, cost_usd: float | None = 0.01) -> None:
        self.clock, self.verdict, self.findings = clock or Clock(), verdict, findings
        self.model_reported, self.minutes, self.cost_usd = model_reported, minutes, cost_usd
        self.requests: list[Request] = []
        self.next: list[tuple[str, tuple[Finding, ...]]] = []

    def answer(self, request: Request) -> Answer:
        self.requests.append(request)
        if hasattr(self.clock, "advance"):
            self.clock.advance(self.minutes)
        usage = {"billing": "api", "source": "the test adapter", "models": "not reported", "tokens": {"input": 100, "output": 20},
                 "estimated_cost_usd": self.cost_usd if self.cost_usd is not None else "not reported", "billed_cost_usd": None, "turns": 1}
        verdict, findings = self.next.pop(0) if self.next else (self.verdict, self.findings)
        if verdict == CHANGES_REQUESTED and not findings:
            path = min(changed_paths(request), default=NO_PATH)
            findings = (Finding("blocking", path, "The test adapter requests a change here."),)
        return Answer(self.model_reported, usage, findings, verdict)

    def describe(self) -> str:
        return "test"

