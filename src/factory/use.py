"""Counting use (CR-009): what the factory observed in its own run records.

Specification: docs/03-architecture/spec/model-provider.md, section 6.

The sums are made per access identifier and per model, from the run records
of the records branch and from nothing else. They are the use the factory
observed: use of the same access outside the factory is not in them, and an
estimated cost is an estimate of the tool, not a payment.

`not reported` is never zero. A run that reports no usage is counted as a run
whose use is unknown; a kind of token that one run does not report makes the
sum of that kind a lower bound, and the row says so.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

NOT_REPORTED = "not reported"
# The list prices the factory estimates with, data beside the code (model-prices.json); the assistant and the role runs use them.
USD_PER_MILLION = {model: (price["input"], price["output"]) for model, price in
                   json.loads((Path(__file__).with_name("model-prices.json")).read_text(encoding="utf-8"))["usd_per_million_tokens"].items()}
KINDS = ("input", "output", "cache_creation", "cache_read")
SEVERAL_MODELS = "several models"


@dataclass
class UseRow:
    """The use of one access with one model.

    `runs` counts the runs that touch this row; a run that reports two models
    counts in the row of each. `unknown_runs` are the runs among them whose
    use is not reported at all. `lower_bound` names the kinds of token for
    which at least one run reported no value, so that the sum is a lower
    bound. `cost_unknown_runs` are the runs without a cost estimate.
    """
    credential: str
    model: str
    runs: int = 0
    unknown_runs: int = 0
    tokens: dict[str, int] = field(default_factory=lambda: {kind: 0 for kind in KINDS})
    lower_bound: set[str] = field(default_factory=set)
    estimated_cost_usd: float = 0.0
    cost_unknown_runs: int = 0


def _number(value: Any) -> bool:
    return type(value) in (int, float) and value >= 0


def use_by_access(records: Iterable[Any]) -> list[UseRow]:
    """The sums per access identifier and model over the run records among `records`.

    `records` are objects with `kind` and `data`, as the records branch gives
    them. Where a run is counted:

    - a run without reported usage: under the model it asked for, as a run whose use is unknown;
    - a run that reports its models: under each model, with the tokens of that model;
    - a run that reports only totals: under the model it reports, or the one it asked for;
    - the cost estimate of a run: under its model if the run names exactly one,
      otherwise in the row `several models` of the access, because the tool
      reports one estimate per run.
    """
    rows: dict[tuple[str, str], UseRow] = {}

    def row(credential: str, model: str) -> UseRow:
        return rows.setdefault((credential, model), UseRow(credential, model))

    def add_tokens(target: UseRow, tokens: Any) -> None:
        for kind in KINDS:
            value = tokens.get(kind, NOT_REPORTED) if isinstance(tokens, dict) else NOT_REPORTED
            if type(value) is int and value >= 0:
                target.tokens[kind] += value
            else:
                target.lower_bound.add(kind)

    for record in records:
        if record.kind != "run":
            continue
        provenance = record.data["provenance"]
        credential = provenance.get("credential", NOT_REPORTED)
        reported = provenance["model_reported"]
        one_model = reported if reported != NOT_REPORTED else provenance["model_requested"]
        usage = provenance["usage"]
        if not isinstance(usage, dict):
            unknown = row(credential, provenance["model_requested"])
            unknown.runs += 1
            unknown.unknown_runs += 1
            continue
        models = usage.get("models")
        if isinstance(models, dict) and models:
            touched = [row(credential, name) for name in sorted(models)]
            for target, name in zip(touched, sorted(models)):
                target.runs += 1
                add_tokens(target, models[name])
            cost_row = touched[0] if len(touched) == 1 else row(credential, SEVERAL_MODELS)
            if cost_row not in touched:
                cost_row.runs += 1
        else:
            cost_row = row(credential, one_model)
            cost_row.runs += 1
            add_tokens(cost_row, usage.get("tokens"))
        cost = estimate_of(usage)
        if cost is None:
            cost_row.cost_unknown_runs += 1
        else:
            cost_row.estimated_cost_usd += cost
    return [rows[key] for key in sorted(rows)]


def estimate_of(usage: Any) -> float | None:
    """The cost estimate in the usage a run reported, or None if it reported none."""
    if not isinstance(usage, dict):
        return None
    # the form of run records before work package 11 names the estimate `cost_usd`
    cost = usage["estimated_cost_usd"] if "estimated_cost_usd" in usage else usage.get("cost_usd")
    return cost if _number(cost) else None


def estimate_cost(model: str, tokens: Any) -> float | str:
    """The cost of the reported input and output tokens at the list price of the model, or `not reported` where the model has no
    price or a count is missing: the factory never guesses a price (model provider, section 6)."""
    price = USD_PER_MILLION.get(model)
    counts = [tokens.get(kind) for kind in ("input", "output")] if isinstance(tokens, dict) else [None, None]
    if price is None or not all(type(count) is int and count >= 0 for count in counts):
        return NOT_REPORTED
    return round((counts[0] * price[0] + counts[1] * price[1]) / 1e6, 6)


def cost_text(usage: Any, model: str) -> str:
    """The estimate of a role run in words: the amount, or why there is none."""
    cost = estimate_of(usage)
    return f"estimated cost {cost:.4f} USD" if cost is not None else f"cost not estimated: no list price for the model {model}"


def as_data(rows: list[UseRow]) -> list[dict[str, Any]]:
    """The rows in the form of `factory use --json`."""
    return [{"access": r.credential, "model": r.model, "runs": r.runs, "unknown_runs": r.unknown_runs, "tokens": dict(r.tokens),
             "lower_bound": sorted(r.lower_bound), "estimated_cost_usd": r.estimated_cost_usd,
             "cost_unknown_runs": r.cost_unknown_runs} for r in rows]


def totals(records: Iterable[Any]) -> dict[str, Any]:
    """The use over all run records: the rows, and the sum of the estimates with the runs that gave none.

    A run counts once here, also when its use is spread over the rows of several models.
    """
    records = list(records)
    estimates = [estimate_of(record.data["provenance"]["usage"]) for record in records if record.kind == "run"]
    return {"rows": as_data(use_by_access(records)), "runs": len(estimates), "runs_without_estimate": estimates.count(None),
            "estimated_cost_usd": round(sum(cost for cost in estimates if cost is not None), 6)}


COLUMNS = ("access", "model", "runs", "unknown", *KINDS, "estimated cost (USD)")


def use_table(rows: list[UseRow]) -> str:
    """The sums as text for the owner: one line per access and model, and what the numbers are not."""
    if not rows:
        return "no run record on the records branch"
    lines = []
    for r in rows:
        cells = [r.credential, r.model, str(r.runs), str(r.unknown_runs)]
        cells += [(">= " if kind in r.lower_bound else "") + str(r.tokens[kind]) for kind in KINDS]
        cost = f"{r.estimated_cost_usd:.4f}"
        cells.append(f">= {cost} ({r.cost_unknown_runs} without estimate)" if r.cost_unknown_runs else cost)
        lines.append(cells)
    widths = [max(len(COLUMNS[i]), *(len(line[i]) for line in lines)) for i in range(len(COLUMNS))]
    text = ["  ".join(name.ljust(width) for name, width in zip(COLUMNS, widths)).rstrip(),
            "  ".join("-" * width for width in widths)]
    text += ["  ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip() for line in lines]
    text += ["",
             "Use the factory observed in its own run records. Use of the same access outside the factory is not counted.",
             "unknown: runs that reported no usage; their use is not zero, it is not known.",
             ">=: at least one run did not report this value, so the sum is a lower bound.",
             "The estimated cost is an estimate of the agent's tool, not a price of the provider and not a payment."]
    return "\n".join(text)
