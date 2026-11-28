"""Tests of the sums of use per access identifier and model (src/factory/use.py).

Specification: model provider, section 6, and test MP-05 (CR-009). The run records are prepared here; the
expected sums are computed by hand and written out, so that the test does not repeat the code it checks.
"""

import copy
import json
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from factory.use import SEVERAL_MODELS, use_by_access, use_table

ROOT = Path(__file__).resolve().parents[2]
RUN = yaml.safe_load((ROOT / "tests" / "fixtures" / "records" / "valid" / "run.yaml").read_text(encoding="utf-8"))
BEFORE = yaml.safe_load((ROOT / "tests" / "fixtures" / "records" / "valid" / "run-before-wp11.yaml").read_text(encoding="utf-8"))
SCHEMA = json.loads((ROOT / "schemas" / "factory-run-1.schema.json").read_text(encoding="utf-8"))
NR = "not reported"
SONNET, HAIKU = "claude-sonnet-5-5", "claude-haiku-5-5"


@dataclass
class Record:
    kind: str
    data: dict


def run(credential="CRED-trusscalc-1", usage="keep", model_reported=SONNET, requested=SONNET, **usage_changes):
    data = copy.deepcopy(RUN)
    provenance = data["provenance"]
    provenance.update(credential=credential, model_reported=model_reported, model_requested=requested)
    if usage != "keep":
        provenance["usage"] = usage
    else:
        provenance["usage"].update(usage_changes)
    assert list(Draft202012Validator(SCHEMA).iter_errors(data)) == [], "the prepared run record does not conform"
    return Record("run", data)


def tokens(i, o, cc, cr):
    return {"input": i, "output": o, "cache_creation": cc, "cache_read": cr}


def by_key(rows):
    return {(row.credential, row.model): row for row in rows}


RECORDS = [
    # access 1, one model: 8 / 387 / 6534 / 71932, estimate 0.0372 (the fixture)
    run(),
    # access 1, the same model again: 100 / 1000 / 0 / 5000, estimate 0.05
    run(models={SONNET: tokens(100, 1000, 0, 5000)}, tokens=tokens(100, 1000, 0, 5000), estimated_cost_usd=0.05),
    # access 1, a run interrupted without a result: its use is unknown
    run(usage=NR, model_reported=NR),
    # access 1, two models in one run: 8/387/6534/71932 and 512/40/0/0, one estimate for the run: 0.0411
    run(models={SONNET: tokens(8, 387, 6534, 71932), HAIKU: tokens(512, 40, 0, 0)}, tokens=tokens(520, 427, 6534, 71932),
        estimated_cost_usd=0.0411, model_reported=NR),
    # access 1, a run that reported no cache read for its model and no estimate
    run(models={SONNET: tokens(1, 2, 3, NR)}, tokens=tokens(1, 2, 3, NR), estimated_cost_usd=NR),
    # access 2, one run: 7 / 70 / 700 / 7000, estimate 0.007
    run("CRED-trusscalc-2", models={SONNET: tokens(7, 70, 700, 7000)}, tokens=tokens(7, 70, 700, 7000), estimated_cost_usd=0.007),
    # a work order, a blocker: not run records, not counted
    Record("workorder", {"run": "RUN-20261124T201503Z-3f9a0c"}),
    Record("blocker", {"reason": {"code": "agent_error"}}),
]


@pytest.mark.req("CR-009")
def test_mp05_sums_per_access_identifier_and_model_equal_the_hand_computed_sums():
    rows = by_key(use_by_access(RECORDS))
    assert set(rows) == {("CRED-trusscalc-1", SONNET), ("CRED-trusscalc-1", HAIKU), ("CRED-trusscalc-1", SEVERAL_MODELS),
                         ("CRED-trusscalc-2", SONNET)}

    first = rows[("CRED-trusscalc-1", SONNET)]
    # runs: the fixture, the second, the unknown one, the run with two models, the run without cache read
    assert first.runs == 5 and first.unknown_runs == 1
    # input 8 + 100 + 8 + 1; output 387 + 1000 + 387 + 2; cache creation 6534 + 0 + 6534 + 3; cache read 71932 + 5000 + 71932
    assert first.tokens == {"input": 117, "output": 1776, "cache_creation": 13071, "cache_read": 148864}
    assert first.lower_bound == {"cache_read"}                       # one run did not report it
    # 0.0372 + 0.05; the estimate of the run with two models is not split, and one run reported none
    assert first.estimated_cost_usd == pytest.approx(0.0872) and first.cost_unknown_runs == 1

    haiku = rows[("CRED-trusscalc-1", HAIKU)]
    assert (haiku.runs, haiku.unknown_runs, haiku.tokens) == (1, 0, tokens(512, 40, 0, 0))
    assert haiku.estimated_cost_usd == 0 and haiku.cost_unknown_runs == 0 and haiku.lower_bound == set()

    several = rows[("CRED-trusscalc-1", SEVERAL_MODELS)]
    assert (several.runs, several.tokens) == (1, tokens(0, 0, 0, 0))  # only the estimate of that run stands here
    assert several.estimated_cost_usd == pytest.approx(0.0411)

    second = rows[("CRED-trusscalc-2", SONNET)]
    assert (second.runs, second.unknown_runs, second.tokens) == (1, 0, tokens(7, 70, 700, 7000))
    assert second.estimated_cost_usd == pytest.approx(0.007)


@pytest.mark.req("CR-009", "IR-040")
def test_mp05_run_with_usage_not_reported_is_counted_as_unknown_not_as_zero():
    only_unknown = by_key(use_by_access([run(usage=NR, model_reported=NR), run(usage=NR, model_reported=NR)]))
    (row,) = only_unknown.values()
    assert (row.credential, row.model) == ("CRED-trusscalc-1", SONNET)       # listed under the model it asked for
    assert (row.runs, row.unknown_runs) == (2, 2)
    text = use_table([row])
    line = text.splitlines()[2].split()
    assert line[:4] == ["CRED-trusscalc-1", SONNET, "2", "2"]
    assert "their use is not zero, it is not known" in text

    with_one_known = by_key(use_by_access([run(), run(usage=NR, model_reported=NR)]))[("CRED-trusscalc-1", SONNET)]
    assert (with_one_known.runs, with_one_known.unknown_runs) == (2, 1)
    assert with_one_known.tokens == tokens(8, 387, 6534, 71932)              # the sum of what was reported, and no more


@pytest.mark.req("CR-009", "IR-040")
def test_a_reported_zero_is_a_zero_and_a_missing_value_makes_a_lower_bound():
    zero = by_key(use_by_access([run(models={SONNET: tokens(0, 0, 0, 0)}, tokens=tokens(0, 0, 0, 0), estimated_cost_usd=0)]))
    row = zero[("CRED-trusscalc-1", SONNET)]
    assert row.tokens == tokens(0, 0, 0, 0) and row.lower_bound == set() and row.unknown_runs == 0 and row.cost_unknown_runs == 0

    partial = by_key(use_by_access([run(models=NR, tokens=NR, estimated_cost_usd=NR, model_reported=NR)]))
    row = partial[("CRED-trusscalc-1", SONNET)]
    assert row.lower_bound == {"input", "output", "cache_creation", "cache_read"} and row.cost_unknown_runs == 1
    table = use_table([row])
    assert ">= 0" in table and "(1 without estimate)" in table


@pytest.mark.req("CR-009")
def test_run_records_written_before_work_package_11_are_counted_under_no_access():
    """Older records have no access identifier, and name their estimate `cost_usd`."""
    assert "credential" not in BEFORE["provenance"]
    (row,) = use_by_access([Record("run", BEFORE)])
    assert (row.credential, row.model, row.runs) == (NR, SONNET, 1)
    assert row.tokens == tokens(8, 387, 6534, 71932) and row.estimated_cost_usd == pytest.approx(0.0372)


@pytest.mark.req("CR-009")
def test_table_says_what_the_sums_are_and_what_they_are_not():
    text = use_table(use_by_access(RECORDS))
    lines = text.splitlines()
    assert lines[0].split()[:4] == ["access", "model", "runs", "unknown"]
    assert len([line for line in lines if line.startswith("CRED-")]) == 4
    assert "Use of the same access outside the factory is not counted." in text
    assert "not a price of the provider and not a payment" in text
    assert use_table([]) == "no run record on the records branch"
    assert "billed" not in text.lower()                                      # nothing here claims a payment
