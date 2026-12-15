"""The role adapters `anthropic` and `openai`: one request to the messages API of the provider, with the key the credential
of the role names (RC-016, ADR-0020, point 5, proposed).

Standard library only. The key is read when the request is sent, from the variable or the file the credential names, and
goes into the request header and nowhere else: not into the answer, not into a record, not into an error text.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from factory.role_runs import NOT_REPORTED, Access, Answer, Finding, Ranking, Request, RoleAdapter, RoleRefused

ENDPOINTS = {"anthropic": "https://api.anthropic.com/v1/messages", "openai": "https://api.openai.com/v1/chat/completions"}
ANSWER_FORM = ('Answer with one JSON object and nothing else: {"verdict": "ok" or "changes_requested", '
               '"findings": [{"severity": "blocking" or "should" or "note", "path": "<a path of the diff, or none>", "text": "<the finding>"}]}')
RANKING_FORM = ('Answer with one JSON object and nothing else: {"ranked": [{"id": "<identifier of a candidate>", "reason": "<at most three '
                'sentences>"}], "left_out": [{"id": "<identifier of a candidate>", "why": "<one line>"}]}')
MAX_TOKENS = 4000
TIMEOUT_SECONDS = 300
ANTHROPIC_VERSION = "2023-06-01"


class HttpRoleAdapter(RoleAdapter):
    """One request, one answer, over HTTPS to the provider the access names; a test gives its own `send`."""

    def __init__(self, access: Access, *, send: Callable[[str, bytes, dict[str, str]], dict[str, Any]] | None = None) -> None:
        if access.provider not in ENDPOINTS:
            raise RoleRefused(f"no role adapter reaches the provider {access.provider!r}; known: {', '.join(sorted(ENDPOINTS))}")
        self.access = access
        self.send = send or _send

    def answer(self, request: Request) -> Answer:
        body, headers = _message(self.access, request, _key(self.access.credential), ANSWER_FORM, MAX_TOKENS)
        return _answer(self.access.provider, self.send(ENDPOINTS[self.access.provider], body, headers))

    def propose(self, request: Request, max_tokens: int) -> Ranking:
        body, headers = _message(self.access, request, _key(self.access.credential), RANKING_FORM, max_tokens)
        return _ranking(self.access.provider, self.send(ENDPOINTS[self.access.provider], body, headers))

    def describe(self) -> str:
        return self.access.provider


def _key(credential: str) -> str:
    """The key the credential names: the value of the variable, else the content of the file. Never shown, never recorded."""
    value = os.environ.get(credential, "").strip()
    if not value:
        try:
            value = Path(credential).read_text(encoding="utf-8").strip() if Path(credential).is_file() else ""
        except OSError:
            value = ""
    if not value:
        raise RoleRefused(f"the credential {credential} names no variable that is set and no file that can be read; the role has no key")
    return value


def _message(access: Access, request: Request, key: str, form: str, max_tokens: int) -> tuple[bytes, dict[str, str]]:
    """The request of the provider's messages API: the instruction of the core as the system text, the inputs as the one user text."""
    instruction = f"{request.instruction} {form}"
    text = "\n\n".join(f"## {one.kind} ({one.ref})\n{one.text}" for one in request.inputs)
    if access.provider == "anthropic":
        body = {"model": access.model, "max_tokens": max_tokens, "system": instruction, "messages": [{"role": "user", "content": text}]}
        headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}
    else:
        body = {"model": access.model, "max_completion_tokens": max_tokens, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": instruction}, {"role": "user", "content": text}]}
        headers = {"Authorization": f"Bearer {key}"}
    return json.dumps(body).encode("utf-8"), {**headers, "content-type": "application/json"}


def _reply(provider: str, reply: dict[str, Any]) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """The JSON object the model answered (empty when its text is none), the model reported and the usage in the run record's form."""
    if provider == "anthropic":
        text = "".join(block.get("text", "") for block in reply.get("content", []) if block.get("type") == "text")
        tokens = {"input": reply.get("usage", {}).get("input_tokens", NOT_REPORTED), "output": reply.get("usage", {}).get("output_tokens", NOT_REPORTED)}
    else:
        text = reply["choices"][0]["message"]["content"]
        tokens = {"input": reply.get("usage", {}).get("prompt_tokens", NOT_REPORTED), "output": reply.get("usage", {}).get("completion_tokens", NOT_REPORTED)}
    try:
        data = json.loads(text)
    except ValueError:
        data = {}
    usage = {"billing": "api", "source": f"the messages API of {provider}", "models": NOT_REPORTED, "tokens": tokens,
             "estimated_cost_usd": NOT_REPORTED, "billed_cost_usd": None, "turns": 1}
    return (data if isinstance(data, dict) else {}), reply.get("model", NOT_REPORTED), usage


def _answer(provider: str, reply: dict[str, Any]) -> Answer:
    """The answer of the provider as the core takes it; a text that is no JSON object leaves no verdict, so the role run fails."""
    data, model, usage = _reply(provider, reply)
    findings = tuple(Finding(str(f.get("severity")), str(f.get("path", "none")), str(f.get("text", "")))
                     for f in data.get("findings", []) if isinstance(f, dict))
    return Answer(model, usage, findings, data.get("verdict"))


def _ranking(provider: str, reply: dict[str, Any]) -> Ranking:
    """The ranking of the General Manager as the core takes it: identifiers and texts only; the core checks the identifiers."""
    data, model, usage = _reply(provider, reply)
    ranked = tuple((str(one.get("id")), str(one.get("reason", ""))) for one in data.get("ranked", []) if isinstance(one, dict))
    left_out = tuple((str(one.get("id")), str(one.get("why", ""))) for one in data.get("left_out", []) if isinstance(one, dict))
    return Ranking(model, usage, ranked, left_out)


def _send(url: str, body: bytes, headers: dict[str, str]) -> dict[str, Any]:
    """POST the body and return the JSON of the reply. The text of an error reply is not repeated: it may quote the request."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers, method="POST"), timeout=TIMEOUT_SECONDS) as reply:
            return json.loads(reply.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RoleRefused(f"{url} answered {exc.code}; the role did not run") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RoleRefused(f"the request to {url} failed ({exc.__class__.__name__}); the role did not run") from None
