"""What a manager keeps on this machine: its conversation, its prepared actions and the log of its use (ADR-0027, point 3;
ADR-0029, point 4). Files of the human's state beside the configuration, never in a project: unsigned, safe to delete, and
read by no check of the core and by no gate.

The General Manager has one folder, `general-manager`; the Operations Manager one per project, `operations-manager/<clone>`,
so the conversation of one project can never be the one of another.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from factory import general_manager, local_cache, use as use_module
from factory.application.config import config_file

USE_LOG = "use.jsonl"                           # one line per question: time, model, tokens, rounds; no text, no key
_FILE = "conversation.yaml"


class State(general_manager.Store):
    """The folder of one manager. The runs and the proposals of `gm run` lie in the folder of the General Manager too."""

    @property
    def use_log(self) -> Path:
        return self.folder / USE_LOG

    def prepared(self) -> list[dict[str, Any]]:
        return self._read(self.folder / "prepared")

    def write_prepared(self, action: dict[str, Any]) -> None:
        self.write(action, "prepared")

    def turns(self) -> list[dict[str, Any]]:
        """The questions of the conversation with their answers, the oldest first; empty where there is none."""
        try:
            found = yaml.safe_load(local_cache.read_text(self.folder / _FILE))
        except FileNotFoundError:
            return []
        return found["turns"] if isinstance(found, dict) else []

    def write_turns(self, turns: list[dict[str, Any]]) -> None:
        local_cache.write_in_one_step(self.folder / _FILE, yaml.safe_dump({"turns": turns}, sort_keys=False, allow_unicode=True))

    def use_of(self, day: datetime) -> list[dict[str, Any]]:
        """The use of every question of that day, in UTC, also of conversations that were deleted since."""
        lines = local_cache.read_text(self.use_log).splitlines() if self.use_log.is_file() else []
        return [entry for entry in map(json.loads, lines) if entry["at"].startswith(day.strftime("%Y-%m-%d"))]


def of_workspace() -> State:
    return State(general_manager.folder())


def of_project(repo: Path | str) -> State:
    return State(config_file().with_name("operations-manager") / local_cache.state_folder(repo).name)


def cost_of(usage: dict[str, Any]) -> float | None:
    """The estimate for the tokens of one answer; None where the price of the model is not known, never zero."""
    cost = use_module.estimate_cost(usage["model"], {"input": usage["input_tokens"], "output": usage["output_tokens"]})
    return None if cost == use_module.NOT_REPORTED else cost


def summed(uses: list[dict[str, Any]]) -> dict[str, Any]:
    """The meter over some answers (FR-204). A cost that is not known makes the sum a lower bound, and the meter says of how many."""
    costs = [cost_of(usage) for usage in uses]
    known = [cost for cost in costs if cost is not None]
    return {"questions": len(uses), "input_tokens": sum(usage["input_tokens"] for usage in uses),
            "output_tokens": sum(usage["output_tokens"] for usage in uses),
            "estimated_cost_usd": round(sum(known), 6) if known or not uses else None, "without_estimate": costs.count(None)}
