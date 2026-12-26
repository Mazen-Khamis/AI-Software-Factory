"""`factory export --public FOLDER`: a static, read-only snapshot of the command center (FR-166, FR-194; changed with RC-007).

The folder holds one page and the answers it shows, and nothing else. The page is the built frontend (ADR-0017), made
to open from the folder without a server: a browser loads no module and no stylesheet from a folder, so the one script
and every stylesheet of the build are written into the page, and the answers stand at its head as `window.FACTORY_DATA`,
with `window.FACTORY_READ_ONLY` so that the page offers no control and asks nothing of a server.

What must not get out is kept out here, not in the frontend: the answers are derived without the folder of the project,
every command and every next step is taken out (RC-007), also a command or a path of a machine inside a text of a record
(FR-166), everything is scrubbed of what has the form of a secret, the token of the page is taken out, and a project that
is not `open` is refused before anything is written.

The rule for a text is coarse and fails closed: a line is cut from the first word that may name a place on a machine to
its end, also where that loses prose, a glob or a relative path with backslashes; a web address loses its query. This
filter is the second line of defence; the first is the confidentiality level `open`, which the human gives a project
whose texts may be read by everybody.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from factory import code_graph
from factory.application import overview as overview_view, portfolio as portfolio_module, workflow
from factory.application.scrub import scrubbed
from factory.center import plans_service, resources

DIST = Path(__file__).resolve().parent / "next" / "dist"
TOKENS = Path(__file__).resolve().parent / "tokens.css"
MARKER = "factory-export.json"                 # what makes a folder one that an export may write again
NO_SESSION = {"open": False, "session": None, "valid_until": None, "approvals_left": None, "ended": [], "plans": [], "policy": None}
_MODULE = re.compile(r'[ \t]*<script type="module"[^>]*\bsrc="([^"]+)"></script>\n?')
_STYLESHEET = re.compile(r'[ \t]*<link rel="stylesheet"[^>]*\bhref="([^"]+)">\n?')
_TOKEN = re.compile(r'[ \t]*<meta name="factory-token" content="">\n?')
# A command line inside a text: `factory`, a subcommand, and the words, options and quoted values that belong to it.
SUBCOMMANDS = ("approve", "chain", "decide", "doctor", "export", "gm", "graph", "inbox", "init", "intent", "look", "merge",
               "overview", "plan", "portfolio", "projects", "pull", "reject", "resume", "roles", "run", "serve", "session", "shipped",
               "status", "use", "verify", "workflow")
_COMMAND = re.compile(rf"""\bfactory (?:{'|'.join(SUBCOMMANDS)})\b"""
                      r"""(?: +(?:--?[a-z][\w-]*(?:=\S+)?|"[^"\n]{0,500}"|'[^'\n]{0,500}'|<[^>\n]{0,200}>|[A-Z]{2,}(?:-[\w…]+)*|draft/TASK-\d+|"""
                      rf"""(?:{'|'.join(SUBCOMMANDS)}|task|change|retry|abandon|open|close|list|add|remove|pause|proposals|dismiss)\b))*""")
PATH = "[a local path]"
# A web address keeps its scheme, host and path; no IP address and no name of this machine is one.
_WEB = re.compile(r"https?://(?:[\w-]+\.)+(?!local(?:host|domain)?(?![\w-]))[a-z][\w-]*(?::\d+)?(?:/[\w./-]*)?", re.IGNORECASE)
# What may name a place on a machine: a backslash, a percent escape, file:, a drive, a home folder, a loopback host, or a
# slash that begins a path, also in -I/usr/include; not /v0/, the routes of the contract, and not a slash after a name.
_SIGN = re.compile(r"\\|%[0-9a-f]{2}|\bfile:(?=\S)|(?<![a-z])[a-z]:/|~(?:[a-z_][\w.-]*)?/|localhost|\b127\.\d|0\.0\.0\.0|\[::1\]"
                   r"|(?:^[^\w.]*|[^\w.-]|(?<!\w)-[a-z])/(?!v0/)[^/]", re.IGNORECASE)


class ExportRefused(Exception):
    """Nothing was written: the project may not be shown in public, or the folder is not one to write into."""


def answers(project: Path | str, records, plans: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every answer the page asks for, by the path after `/v0/`; `plans` as `factory plan list` delivers them.
    Raises ExportRefused for a project that is not open."""
    overview = overview_view.overview(project, records)
    if overview["frame"]["confidentiality"] != "open":
        raise ExportRefused(f"the project {overview['frame']['project']} has the confidentiality level "
                            f"'{overview['frame']['confidentiality']}'; only an open project is exported")
    overview["project"] = {}                                   # the folder of the project stays on this machine
    name = overview["frame"]["project"]

    here = _folders(project, Path(project).resolve(), Path.home())

    def envelope(resource: str, data: dict[str, Any], outcome: str = "done") -> dict[str, Any]:
        made = resources.envelope(resource, {"outcome": outcome, "next": None, "error": None}, _without_commands_and_paths(data, here), name,
                                  overview["commit"])
        made["derived"]["source"] = "export"
        return scrubbed(made)

    made = {"overview": envelope("overview", resources.overview(overview)),
            "inbox": envelope("inbox", resources.inbox(overview)),
            "portfolio": envelope("portfolio", _portfolio(overview)),
            "projects": envelope("projects", resources.projects(overview)),
            f"projects/{name}": envelope("project", resources.project(overview)),
            f"projects/{name}/graph": envelope("graph", resources.graph(overview, _graph(project))),
            f"projects/{name}/workflow": envelope("workflow", resources.workflow(overview, workflow.workflow(project, records))),
            f"projects/{name}/plans": envelope("plans", resources.plans(overview, {"plans": plans})),
            f"projects/{name}/session": envelope("session", resources.session(overview, NO_SESSION)),
            "proposals": envelope("proposals", resources.proposals({"proposals": [], "last_run": None}))}
    for plan in plans:
        made[f"plans/{plan['plan']}/live"] = envelope("plan-live", plans_service.live(plan["plan"], plan, None, None))
    for requirement in overview["requirements"]:
        chain = overview_view.chain(project, records, requirement["id"])
        made[f"projects/{name}/chains/{requirement['id']}"] = envelope("chain", resources.chain(overview, chain))
    return made


def _portfolio(overview: dict[str, Any]) -> dict[str, Any]:
    """The resource `portfolio` for the one exported project: its entry as `factory portfolio` would list it, without the
    registry, the folder, a session or a stored result of `doctor` and `init`, which belong to the machine."""
    entry = resources.overview(overview)["projects"][0]
    name, light = entry["project"]["id"], {key: overview["light"][key] for key in ("status", "rule", "text")}
    items = [{**item, "project": name} for item in overview["waiting"]]
    return {"registry": None, "errors": [], "inbox": items,
            "projects": [{"project": entry["project"], "commit": overview["commit"], "light": light, "waiting": overview["waiting"],
                          "blockers": [item for item in overview["waiting"] if item["kind"] == "blocker"], "runs": entry["runs"],
                          "last_activity": entry["last_activity"], "session": dict(portfolio_module.NO_SESSION),
                          "setup": {name: None for name in portfolio_module.SETUP_COMMANDS}}],
            "totals": {"projects": 1, "readable": 1, "waiting": len(items), "blockers": sum(item["kind"] == "blocker" for item in items),
                       "by_status": {status: int(light["status"] == status) for status in ("blocked", "attention", "ok", "unknown")}},
            "activity": {"events": [{**event, "project": name} for event in overview["activity"]["events"]],
                         "total": overview["activity"]["total"]}}


def _folders(*folders: Path | str) -> re.Pattern[str]:
    """These folders of the exporting machine with either slash, single or doubled, for a text that holds one after other
    letters or with a space before its first sign. A folder of a single name is left to _SIGN."""
    names = [[re.escape(part) for part in re.split(r"[\\/]+", str(folder)) if part and part[-1] != ":"] for folder in folders]
    return re.compile("|".join(r"(?<![\\/])[\\/]+" + r"[\\/]+".join(parts) + r"(?!\w)" for parts in names if len(parts) > 1) or "(?!)", re.IGNORECASE)


def _without_paths(text: str, here: re.Pattern[str]) -> str:
    """The text with each line cut from the first word that may name a place on a machine to its end: a folder may hold
    spaces, so what follows is lost with it. A web address loses its query and fragment, whatever they hold."""
    return "".join(_cut(line, here) for line in text.splitlines(keepends=True))


def _cut(line: str, here: re.Pattern[str]) -> str:
    kept, end = "", line[len(line.rstrip()):]
    folder = here.search(line)
    words = re.findall(r"\s+|\S+", line[:folder.start() + 1] if folder else line)
    for word in words[:-1] if folder else words:                 # the last word of the cut line is where the folder begins
        web = _WEB.search(word)
        before, rest = (word[:web.start()], word[web.end():]) if web else (word, "")
        rest, *query = re.split("[?#]", rest, maxsplit=1) if web else [rest]
        if _SIGN.search(before) or _SIGN.search(rest):
            return kept + PATH + end
        kept += before + (web[0] if web else "") + rest
        if query and _SIGN.search(query[0]):                     # the folder it names may go on after a space
            return f"{kept} {PATH}{end}"
    return kept + PATH + end if folder else kept


NOWHERE = _folders()
NOT_PUBLIC = ("command", "next", "job", "agent_job")            # what to run, what is next and who works on it (FR-166, issue #149)


def _without_commands_and_paths(value: Any, here: re.Pattern[str] = NOWHERE) -> Any:
    """The same data with every command taken out, also inside a text, and every path of a machine: a public snapshot tells
    nobody what to run; `here` finds the folders of this machine. The fields stay, null, so that the answers still conform to the contract."""
    if isinstance(value, dict):
        return {key: None if key in NOT_PUBLIC else {name: None for name in part} if key == "commands" else _without_commands_and_paths(part, here)
                for key, part in value.items()}
    if isinstance(value, str):
        return _without_paths(_COMMAND.sub("[a command]", value), here)
    return [_without_commands_and_paths(part, here) for part in value] if isinstance(value, list) else value


def _graph(project: Path | str) -> dict[str, Any]:
    """The graph of the code, or none if its file is not taken: an export does not fail for it."""
    try:
        graph = code_graph.read(project)
        for node in graph["nodes"]:              # on Windows the file of a node has backslashes, which a text loses
            node["file"] = node["file"] and node["file"].replace("\\", "/")
        return graph
    except code_graph.GraphRefused:
        return {"available": False, "origin": None, "nodes": [], "links": [], "truncated": False}


def page(made: dict[str, dict[str, Any]], dist: Path = DIST) -> str:
    """The built page as one file: the answers at the head, the script and the stylesheets inside it, no token and
    nothing that names a server. Raises ExportRefused when the build holds more than one script."""
    scripts = sorted((dist / "assets").glob("*.js"))
    if len(scripts) != 1:
        raise ExportRefused(f"the built frontend holds {len(scripts)} scripts under {dist / 'assets'}; a page that opens from a "
                            "folder can hold one, and the export writes nothing")
    text = (dist / "index.html").read_text(encoding="utf-8")
    data = json.dumps(made).replace("</", "<\\/")               # never ends the script it stands in
    text = text.replace("<head>\n", f"<head>\n  <script>window.FACTORY_READ_ONLY=true;window.FACTORY_DATA={data};</script>\n", 1)
    text = _STYLESHEET.sub(lambda found: f"  <style>{_asset(dist, found[1]).read_text(encoding='utf-8').strip()}</style>\n", text)
    text = _MODULE.sub("", text)
    script = scripts[0].read_text(encoding="utf-8").replace("</script", "<\\/script")
    text = text.replace("</body>", f"<script>{script}</script></body>", 1)   # after the root it draws into, as a module would
    return _TOKEN.sub("", text)


def _asset(dist: Path, reference: str) -> Path:
    """The file a reference of the page names: the tokens, or an asset of the build under its name."""
    name = reference.rsplit("/", 1)[-1]
    return TOKENS if name == TOKENS.name else dist / "assets" / name


def write(folder: Path | str, made: dict[str, dict[str, Any]], dist: Path = DIST) -> list[str]:
    """Write the snapshot. Returns the names of the files. Raises ExportRefused for a folder that holds something else."""
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()) and not (folder / MARKER).is_file():
        raise ExportRefused(f"{folder} is not empty and was not written by an export; name an empty or a new folder")
    files = {"index.html": page(made, dist), MARKER: json.dumps({"schema": resources.SCHEMA, "answers": sorted(made)}, indent=2) + "\n"}
    for path, envelope in made.items():
        files["data/" + path.replace("/", "-") + ".json"] = json.dumps(envelope, indent=2) + "\n"
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return sorted(files)
