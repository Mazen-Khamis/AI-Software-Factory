"""The graph of the code of a project, read from the file an external tool wrote (FR-165, proposed with RC-006).

The factory never runs the tool. A human runs Graphify (PyPI package
`graphifyy`, tried with version 0.9.125) with `--code-only`, which parses the
code locally and calls no model, and it writes `graphify-out/graph.json` into
the project folder. This module reads that file and gives it the form of the
resource `graph` of the contract `factory/command-center/0`.

The file has no published schema and the tool is before version 1.0, so the
reader is strict: it takes one version of the form, and it refuses a file in
which any part says it does not come from the code parser.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from factory import shell

FOLDER = "graphify-out"
FILE = "graph.json"
COMMIT_FILE = "commit"                         # written by the human next to the graph: the commit it was made from
SCHEMA_VERSION = 1                             # `graph.schema_version` of the files this reader was written for
FROM_THE_PARSER = "ast"                        # `_origin` of everything `--code-only` writes
PROVENANCE = ("EXTRACTED", "INFERRED", "AMBIGUOUS")
MOST_NODES, MOST_LINKS = 2000, 6000            # what one answer carries at most
# Git writes the file itself: `>` of PowerShell 5.1 would write it in UTF-16.
HOW_TO_MAKE = (f"{shell.in_words('graphify extract . --code-only')}, then "
               f"{shell.in_words('git log -1 --format=%H --output=graphify-out/commit')}; "
               "in the project folder, in a container without a provider key; the factory never runs it")


class GraphRefused(Exception):
    """The file is there and is not taken: it has another form, or parts of it are not from the code parser."""


def read(project: Path | str) -> dict[str, Any]:
    """The resource `graph` without its project: `available` false if no file is there. Raises GraphRefused."""
    path = Path(project) / FOLDER / FILE
    if not path.is_file():
        return {"available": False, "origin": None, "nodes": [], "links": [], "truncated": False}
    try:
        made = json.loads(path.read_text(encoding="utf-8"))
        about, nodes, links = made["graph"], made["nodes"], made["links"]
        version = about["schema_version"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise GraphRefused(f"{path} is not a graph file of Graphify: {type(exc).__name__}") from None
    if version != SCHEMA_VERSION:
        raise GraphRefused(f"{path} has the schema version {version}; this reader was written for version {SCHEMA_VERSION}")
    foreign = [part for part in links if part.get("_origin") != FROM_THE_PARSER]
    foreign += [part for part in nodes if part.get("_origin") not in (FROM_THE_PARSER, None)]
    if foreign:
        raise GraphRefused(f"{path} holds {len(foreign)} parts that do not come from the code parser; "
                           "only a graph made with --code-only, without a model, is shown")
    origin = {"tool": "graphify", "version": str(about["graphify_version"]), "options": ["--code-only"], "model_calls": False,
              "generated_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    commit = _commit_beside(path)
    if commit:
        origin["commit"] = commit
    kept = nodes[:MOST_NODES]
    names = {node["id"] for node in kept}
    between = [link for link in links if link["source"] in names and link["target"] in names][:MOST_LINKS]
    return {"available": True, "origin": origin,
            "nodes": [{"id": node["id"], "label": node["label"], "kind": node.get("file_type", "unknown"),
                       "file": node.get("source_file"), "community": node.get("community")} for node in kept],
            "links": [{"source": link["source"], "target": link["target"], "relation": link["relation"],
                       "provenance": link["confidence"] if link.get("confidence") in PROVENANCE else "AMBIGUOUS"}
                      for link in between],
            "truncated": len(kept) < len(nodes) or len(between) < len(links)}


def in_project(file: str, project: Path | str | None) -> str | None:
    """The file of a node from the folder of the project on, with forward slashes; None if it lies elsewhere or cannot be told.
    The tool names whole paths if it was started with one; without `project` only a file that is named from it on is taken."""
    file, folder = file.replace("\\", "/"), str(project or "").replace("\\", "/").rstrip("/") + "/"
    if len(folder) > 1 and file.lower().startswith(folder.lower()):
        file = file[len(folder):]
    file = file.removeprefix("./")
    return None if not file or file.startswith(("/", "~")) or ":" in file or ".." in file.split("/") else file


def _commit_beside(graph_file: Path) -> str | None:
    """The commit the human wrote next to the graph, if it is one."""
    try:
        text = (graph_file.parent / COMMIT_FILE).read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return None
    return text if re.fullmatch(r"[0-9a-f]{40}", text) else None


def file_state(project: Path | str) -> str:
    """A text that changes when the graph file was written again."""
    try:
        found = (Path(project) / FOLDER / FILE).stat()
    except OSError:
        return "no graph"
    return f"{found.st_mtime_ns} {found.st_size}"
