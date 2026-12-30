"""The one way the factory talks with the model of a conversation: the key, one call of the provider, the rounds of tools
and the log of the use. The assistant of the command center (ADR-0012) and the two managers (ADR-0027, ADR-0029) use it.

The key is read from `FACTORY_ASSISTANT_API_KEY`, is sent to the provider only, and is in no answer, no message and no
file (SR-046). What a tool returns is text for the model and adds no tool.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from factory import local_cache

KEY_VARIABLE = "FACTORY_ASSISTANT_API_KEY"      # never ANTHROPIC_API_KEY: the coding agent would then bill the API (ADR-0012, proposed)
MODEL_VARIABLE = "FACTORY_ASSISTANT_MODEL"
# The address and the default model are data beside this module, the list prices beside `factory.use`: the core names no model and no agent (IR-001).
PROVIDER = json.loads((Path(__file__).with_name("assistant-provider.json")).read_text(encoding="utf-8"))
DEFAULT_MODEL, API_URL, API_VERSION = PROVIDER["default_model"], PROVIDER["url"], PROVIDER["version"]
MAX_TOKENS = 1024                               # of one answer of the model
TIMEOUT = 60.0                                  # seconds for one call of the provider
MAX_TOOL_ROUNDS = 5
TOO_MANY_ROUNDS = "tool_rounds"                 # why `converse` stopped, beside the reasons of the provider


@dataclass(frozen=True)
class Access:
    """How a conversation reaches its model. Without a key it is not configured."""
    key: str | None
    model: str = DEFAULT_MODEL
    url: str = API_URL
    log: Path | None = None                     # where the use of each question is kept; None keeps none
    projects: tuple[str, ...] = ()              # projects that are not open and that the owner listed for the assistant


def access_from_environment(log: Path | None = None, projects: tuple[str, ...] = ()) -> Access:
    return Access(os.environ.get(KEY_VARIABLE) or None, os.environ.get(MODEL_VARIABLE) or DEFAULT_MODEL, log=log, projects=projects)


class ProviderFailed(Exception):
    """The model provider gave no answer. Arguments: a code and words a person can act on, without the key."""


def _failure(status: int, body: bytes, key: str) -> tuple[str, str]:
    """A code and a sentence for an answer of the provider that is not a success. The key is taken out of its words."""
    try:
        said = str(json.loads(body)["error"]["message"])
    except (ValueError, KeyError, TypeError):
        said = "no reason given"
    said = said.replace(key, "[key]")[:300]
    if status in (401, 403):
        return "provider_refused_key", f"the model provider refused the key (HTTP {status}); check the variable {KEY_VARIABLE}"
    if status == 429:
        return "provider_limit", f"a limit of the model provider is reached (HTTP 429): {said}"
    if status >= 500:
        return "provider_unreachable", f"the model provider is not available (HTTP {status})"
    return "provider_error", f"the model provider answered HTTP {status}: {said}"


def post(access: Access, body: dict[str, Any]) -> dict[str, Any]:
    """One call of the Messages API with the standard library. Raises ProviderFailed."""
    request = urllib.request.Request(access.url, data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "x-api-key": access.key, "anthropic-version": API_VERSION, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise ProviderFailed(*_failure(exc.code, exc.read(), access.key)) from None
    except (OSError, ValueError) as exc:        # no connection, a timeout, or an answer that is not JSON
        raise ProviderFailed("provider_unreachable", f"the model provider did not answer ({type(exc).__name__})") from None


def converse(access: Access, system: str, tools: list[dict[str, Any]], messages: list[dict[str, Any]], usage: dict[str, Any],
             run_tools: Callable[[list[dict[str, Any]]], list[dict[str, Any]]], call=post, *, max_tokens: int = MAX_TOKENS,
             rounds: int = MAX_TOOL_ROUNDS) -> tuple[str, str | None]:
    """The text of the model and why it stopped, after at most `rounds` rounds of tools. `run_tools` gives the results of the
    tools one answer asked for; `usage` is counted up as the calls are made."""
    while True:
        reply = call(access, {"model": access.model, "max_tokens": max_tokens, "system": system, "tools": tools, "messages": messages})
        for kind in ("input_tokens", "output_tokens"):
            usage[kind] += int((reply.get("usage") or {}).get(kind) or 0)
        content = reply.get("content") or []
        if reply.get("stop_reason") != "tool_use":
            return "".join(block.get("text", "") for block in content if block.get("type") == "text").strip(), reply.get("stop_reason")
        if usage["rounds"] == rounds:
            return "", TOO_MANY_ROUNDS
        messages = [*messages, {"role": "assistant", "content": content}, {"role": "user", "content": run_tools(content)}]
        usage["rounds"] += 1


def log_use(path: Path | None, usage: dict[str, Any]) -> bool:
    """Add the use of one question to the log: time, model, tokens, rounds. Returns whether it was written."""
    if path is None or not usage["input_tokens"] + usage["output_tokens"]:
        return False
    line = json.dumps({"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                       **{key: usage[key] for key in ("model", "input_tokens", "output_tokens", "rounds")}})
    try:
        with local_cache.lock_of(path):
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8", newline="\n") as log:
                log.write(line + "\n")
    except OSError:
        return False                            # the answer says `logged: false`; a question is not lost for its log
    return True
