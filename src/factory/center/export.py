"""`factory export --public FOLDER`: a static, read-only snapshot of the command center (FR-166; changed with RC-007).

The folder holds the frontend and the answers it shows, and nothing else. It
opens from the folder without a server, so the frontend is written out as one
plain script and the answers as one script of data; a browser loads neither
modules nor JSON from a folder.

What must not get out is kept out here, not in the frontend: the answers are
derived without the folder of the project, every command and every next step
is taken out (RC-007), everything is scrubbed of what has the form of a
secret, and a project that is not `open` is refused before anything is written.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from factory import code_graph
from factory.center import resources
from factory.application import overview as overview_view, workflow
from factory.application.scrub import scrubbed

STATIC = Path(__file__).resolve().parent / "static"
# every module of the frontend, each after the ones it imports
MODULES = ("data.js", "state.js", "shared.js", "viz/svg.js", "viz/workflow.js", "viz/graph.js", "viz/timeline.js", "inspector.js",
           "palette.js", "bottom.js", "screens/mission.js", "screens/projects.js", "screens/project.js", "screens/chain.js",
           "screens/plans.js", "screens/decisions.js", "screens/lists.js", "screens/workflows.js", "app.js")
MARKER = "factory-export.json"                 # what makes a folder one that an export may write again
_IMPORT_NAMES = re.compile(r'^import \{([^}]*)\} from "([^"]+)";$', re.M)
_IMPORT_ALL = re.compile(r'^import \* as (\w+) from "([^"]+)";$', re.M)
_EXPORT = re.compile(r"^export ((?:async )?function|const) (\w+)", re.M)


class ExportRefused(Exception):
    """Nothing was written: the project may not be shown in public, or the folder is not one to write into."""


def bundle(static: Path = STATIC) -> str:
    """The modules of the frontend as one plain script: each module a function that returns what it exports."""
    parts = ['"use strict";', "const modules = {};"]
    for name in MODULES:
        source = (static / name).read_text(encoding="utf-8")
        exported = [found[1] for found in _EXPORT.findall(source)]
        source = _IMPORT_NAMES.sub(lambda found: f'const {{{found[1]}}} = modules["{found[2]}"];', source)
        source = _IMPORT_ALL.sub(lambda found: f'const {found[1]} = modules["{found[2]}"];', source)
        source = _EXPORT.sub(lambda found: f"{found[1]} {found[2]}", source)
        parts.append(f'modules["/{name}"] = (function () {{\n{source}\nreturn {{ {", ".join(exported)} }};\n}})();')
    return "\n".join(parts) + "\n"


def answers(project: Path | str, records, plans: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every answer the screens ask for, by the path they ask at; `plans` as `factory plan list` delivers them.
    Raises ExportRefused for a project that is not open."""
    overview = overview_view.overview(project, records)
    if overview["frame"]["confidentiality"] != "open":
        raise ExportRefused(f"the project {overview['frame']['project']} has the confidentiality level "
                            f"'{overview['frame']['confidentiality']}'; only an open project is exported")
    overview["project"] = {}                                   # the folder of the project stays on this machine
    name, done = overview["frame"]["project"], {"outcome": "done", "next": None, "error": None}

    def envelope(resource: str, data: dict[str, Any]) -> dict[str, Any]:
        made = resources.envelope(resource, done, _without_commands(data), name, overview["commit"])
        made["derived"]["source"] = "export"
        return scrubbed(made)

    made = {"/v0/overview": envelope("overview", resources.overview(overview)),
            "/v0/inbox": envelope("inbox", resources.inbox(overview)),
            f"/v0/projects/{name}": envelope("project", resources.project(overview)),
            f"/v0/projects/{name}/graph": envelope("graph", resources.graph(overview, _graph(project))),
            f"/v0/projects/{name}/workflow": envelope("workflow", resources.workflow(overview, workflow.workflow(project, records))),
            f"/v0/projects/{name}/plans": envelope("plans", resources.plans(overview, {"plans": plans}))}
    for requirement in overview["requirements"]:
        chain = overview_view.chain(project, records, requirement["id"])
        made[f"/v0/projects/{name}/chains/{requirement['id']}"] = envelope("chain", resources.chain(overview, chain))
    return made


def _without_commands(value: Any) -> Any:
    """The same data with every command taken out: a public snapshot tells nobody what to run."""
    if isinstance(value, dict):
        return {key: None if key == "command" else {name: None for name in part} if key == "commands" else _without_commands(part)
                for key, part in value.items()}
    return [_without_commands(part) for part in value] if isinstance(value, list) else value


def _graph(project: Path | str) -> dict[str, Any]:
    """The graph of the code, or none if its file is not taken: an export does not fail for it."""
    try:
        return code_graph.read(project)
    except code_graph.GraphRefused:
        return {"available": False, "origin": None, "nodes": [], "links": [], "truncated": False}


def write(folder: Path | str, made: dict[str, dict[str, Any]], static: Path = STATIC) -> list[str]:
    """Write the snapshot. Returns the names of the files. Raises ExportRefused for a folder that holds something else."""
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()) and not (folder / MARKER).is_file():
        raise ExportRefused(f"{folder} is not empty and was not written by an export; name an empty or a new folder")
    page = (static / "index.html").read_text(encoding="utf-8")
    page = page.replace('href="/', 'href="').replace('<script type="module" src="/app.js"></script>',
                                                     '<script src="data.js"></script>\n  <script src="bundle.js"></script>')
    page = page.replace('  <script type="module" src="/ask.js"></script>\n', "")       # the assistant is not part of a snapshot
    page = page.replace('  <script type="module" src="/approve.js"></script>\n', "")   # nor is a decision (FR-174, proposed)
    page = page.replace('  <meta name="factory-token" content="">\n', "")              # the token belongs to one start of the server
    files = {"index.html": page, "tokens.css": (static / "tokens.css").read_text(encoding="utf-8"),
             "app.css": (static / "app.css").read_text(encoding="utf-8"), "bundle.js": bundle(static),
             "data.js": f"window.FACTORY_EXPORT = {json.dumps(made)};\n",
             MARKER: json.dumps({"schema": resources.SCHEMA, "answers": sorted(made)}, indent=2) + "\n"}
    for path, envelope in made.items():
        files["data/" + path.removeprefix("/v0/").replace("/", "-") + ".json"] = json.dumps(envelope, indent=2) + "\n"
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return sorted(files)
