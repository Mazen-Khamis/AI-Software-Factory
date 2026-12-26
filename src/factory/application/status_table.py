"""The table of runs of `factory status`: one row per work order, with what GitHub reports of its pull request."""

from __future__ import annotations

from typing import Any

from factory.application.views import short

COLUMNS = ("run", "outcome", "pr", "state", "head", "evidence", "approval", "rejection", "blocker",
           "verify-trusted", "approval-gate")
ACTIONS_APP = "github-actions"


def newest_check(checks: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    """The latest check run of that name by GitHub Actions."""
    mine = [c for c in checks if c.get("name") == name and (c.get("app") or {}).get("slug") == ACTIONS_APP]
    return max(mine, key=lambda c: (c.get("started_at") or "", c.get("id") or 0), default=None)


def latest_check(checks: list[dict[str, Any]], name: str) -> str:
    """Conclusion of the latest check run of that name by GitHub Actions, or its status while it runs."""
    latest = newest_check(checks, name)
    if latest is None:
        return "-"
    return latest.get("conclusion") or latest.get("status") or "-"


def status_rows(records, pulls, checks, full: bool = False) -> list[dict[str, str]]:
    """One row per work order, oldest first.

    `records` are the records of the records branch (objects with `kind`,
    `id` and `data`), `pulls` maps a task branch to its pull request as the
    API reports it, and `checks` maps a commit to its check runs. Nothing is
    asked of anyone here, so the table can be made from recorded data.
    """
    by_kind: dict[str, list] = {}
    for record in records:
        by_kind.setdefault(record.kind, []).append(record)
    decided = {r.data["blocker"]: r.data["decision"] for r in by_kind.get("decision", [])}
    runs = {r.id: r.data for r in by_kind.get("run", [])}
    rows = []
    for order in by_kind.get("workorder", []):
        run_id, task = order.data["run"], order.data["task"]
        run = runs.get(run_id)
        head = run["implementation_commit"] if run and run["implementation_commit"] != "none" else None
        pull = pulls.get(f"factory/{task}/{run_id}")
        evidence = [r for r in by_kind.get("evidence", []) if r.data["agent_run"] == run_id]
        approvals = [r for r in by_kind.get("approval", []) if r.data["covers"][0].get("kind") == "change"
                     and r.data["covers"][0].get("commit") == head]
        rejections = [r for r in by_kind.get("rejection", []) if r.data["covers"][0].get("commit") == head]
        blockers = [r for r in by_kind.get("blocker", []) if r.data["affects"]["run"] == run_id]
        if pull is None:
            state = "-"
        elif pull.get("merged_at"):
            state = "merged"
        else:
            state = pull.get("state") or "-"
        commit_checks = checks.get(head, []) if head else []
        rows.append({
            "run": run_id,
            "outcome": run["outcome"] if run else "open",
            "pr": str(pull["number"]) if pull else "-",
            "state": state,
            "head": (head if full else head[:7]) if head else "-",
            "evidence": ", ".join(f"{short(e.id, full)} {e.data['result']}" for e in evidence) or "-",
            "approval": ", ".join(short(a.id, full) for a in approvals) or "-",
            "rejection": ", ".join(short(r.id, full) for r in rejections) or "-",
            "blocker": ", ".join(f"{short(b.id, full)} {b.data['reason']['code']} ({decided.get(b.id, 'open')})"
                                 for b in blockers) or "-",
            "verify-trusted": latest_check(commit_checks, "verify-trusted"),
            "approval-gate": latest_check(commit_checks, "approval-gate"),
        })
    return rows


def table(rows: list[dict[str, str]], columns: tuple[str, ...] = COLUMNS, empty: str = "no run on the records branch") -> str:
    """The rows as text, one line per run under one line of headings."""
    if not rows:
        return empty
    widths = {c: max(len(c), *(len(row[c]) for row in rows)) for c in columns}
    lines = ["  ".join(c.ljust(widths[c]) for c in columns).rstrip(),
             "  ".join("-" * widths[c] for c in columns)]
    lines += ["  ".join(row[c].ljust(widths[c]) for c in columns).rstrip() for row in rows]
    return "\n".join(lines)
