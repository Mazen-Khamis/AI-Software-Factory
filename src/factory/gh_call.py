"""How a call of `gh` is named in an error message of the core.

The first real change of the owner was refused with "gh api -H failed: gh:
Not Found (HTTP 404)" (OC-01, 29 Nov 2026): the message named a header, and
neither the endpoint nor the method that was wrong. A failed call of `gh`
names what was asked: for `gh api` the method and the endpoint, for any other
command its words, and the exit status of `gh`.

A parameter of a call is never named. Its value can be the body of a comment
or of a pull request. The endpoint is named without its query.
"""

from __future__ import annotations

from typing import Sequence

# The options of `gh api` that take a value, so that the value is not taken for the endpoint.
FIELDS = ("-f", "--raw-field", "-F", "--field", "--input")
WITH_VALUE = FIELDS + ("-X", "--method", "-H", "--header", "-q", "--jq", "-t", "--template", "-p", "--preview",
                       "--hostname", "--cache")


def api_method(args: Sequence[str]) -> str:
    """The method `gh api` sends: the one named, else POST as soon as a parameter is given, else GET."""
    for flag in ("--method", "-X"):
        if flag in args[:-1]:
            return args[args.index(flag) + 1].upper()
    return "POST" if any(arg in FIELDS for arg in args) else "GET"


def api_endpoint(args: Sequence[str]) -> str:
    """The endpoint of a call of `gh api`, without its query; empty if the call names none."""
    rest = list(args[1:])
    while rest:
        arg = rest.pop(0)
        if arg in WITH_VALUE:
            rest[:1] = []
        elif not arg.startswith("-"):
            return arg.split("?", 1)[0]
    return ""


def call_name(args: Sequence[str]) -> str:
    """`gh api GET repos/owner/name/pulls` or `gh pr merge`: what was asked of `gh`, without any parameter."""
    if not args:
        return "gh"
    if args[0] == "api":
        return " ".join(part for part in ("gh api", api_method(args), api_endpoint(args)) if part)
    words = [args[0]] + [arg for arg in args[1:2] if not arg.startswith("-") and arg.replace("-", "a").isalpha()]
    return "gh " + " ".join(words)


def not_run(args: Sequence[str], exc: BaseException) -> str:
    """The message for a call that never ran: `gh` is missing, may not be run, or did not end in time."""
    return f"{call_name(args)} could not be run: {type(exc).__name__}"


def failed(args: Sequence[str], status: int, stderr: bytes) -> str:
    """The message for a call that `gh` ended with an exit status other than zero."""
    return f"{call_name(args)} failed with exit status {status}: {stderr.decode('utf-8', errors='replace').strip()}"
