"""The role adapter `test`: prepared answers, no model, no network (ADR-0020, AT-11)."""

from __future__ import annotations

import json
import re

from factory.adapters.base import Clock

from factory.role_runs import CHANGES_REQUESTED, NO_PATH, Answer, Finding, Ranking, Request, RoleAdapter, changed_paths

_CANDIDATE = re.compile(r"^(C\d+) \| .*? \| .*? \| waiting (\d+) min \| (.*?) \| command: ", re.M)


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
        self.ranking: tuple[tuple[str, str], ...] | None = None        # a prepared ranking of the General Manager (ADR-0021, AT-2)

    def answer(self, request: Request) -> Answer:
        self.requests.append(request)
        if hasattr(self.clock, "advance"):
            self.clock.advance(self.minutes)
        usage = self._usage()
        verdict, findings = self.next.pop(0) if self.next else (self.verdict, self.findings)
        if verdict == CHANGES_REQUESTED and not findings:
            path = min(changed_paths(request), default=NO_PATH)
            findings = (Finding("blocking", path, "The test adapter requests a change here."),)
        text = json.dumps({"verdict": verdict, "findings": [{"severity": f.severity, "path": f.path, "text": f.text} for f in findings]})
        return Answer(self.model_reported, usage, findings, verdict, text)

    def propose(self, request: Request, max_tokens: int) -> Ranking:
        """The candidates oldest first, each with its fact as the reason; or the ranking the test prepared."""
        self.requests.append(request)
        if hasattr(self.clock, "advance"):
            self.clock.advance(self.minutes)
        found = _CANDIDATE.findall(request.inputs[0].text)
        ranked = self.ranking if self.ranking is not None else tuple(
            (cid, fact) for cid, _, fact in sorted(found, key=lambda one: int(one[1]), reverse=True))
        return Ranking(self.model_reported, self._usage(), ranked)

    def _usage(self) -> dict:
        return {"billing": "api", "source": "the test adapter", "models": "not reported", "tokens": {"input": 100, "output": 20},
                "estimated_cost_usd": self.cost_usd if self.cost_usd is not None else "not reported", "billed_cost_usd": None, "turns": 1}

    def describe(self) -> str:
        return "test"

