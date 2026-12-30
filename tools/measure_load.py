"""Measure how long the command center needs to load a project with many records (issue #141, QR-025).

Usage, in the container of the factory, with nothing else running:

    python tools/measure_load.py [--records 900] [--rounds 3] [--source before=/base/src --source after=/w/src]

It makes a throwaway project in a temporary folder: a records branch of that many records, each signed with a throwaway
key (work orders, runs, evidence, approvals of changes and grants of sessions), and a default branch into which two of
three runs are merged. Then it asks the adapters of the local server, as the page does, in four cases:

    cold    a new process, no local cache
    second  the same process, asked again
    record  the same process, after one new record
    warm    a new process, with the cache on disk

Every round works on a fresh copy of the project. With several `--source` folders the rounds alternate between them, so
that a load of the machine meets both. The processes are counted in a round of their own, which is not timed, through
two scripts in front of `git` and `ssh-keygen` (POSIX only). The time to start Python and to import is not included.
"""
import argparse
import base64
import hashlib
import itertools
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ("portfolio", "overview", "inbox", "project", "lifecycle", "network")
CASES = ("cold", "second", "record", "warm")
PROGRAMS = ("git", "ssh-keygen")
NEXT = "refs/heads/one-more-record"             # one valid record on top of the records branch, for the case `record`


# ------------------------------------------------------------ the project

def make_project(folder: Path, records: int) -> Path:
    """A project with that many records and, under NEXT, one more. Returns its repository."""
    sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]
    from helpers.task_project import TaskProject
    folder.mkdir()
    project = TaskProject(folder)
    start = int(time.time()) - 2 * records - 1000             # the committer times increase and must not lie in the future
    project.commit("factory-records", {"README.md": b"Records of the factory.\n"}, key=project.factory, parents=[], when=start)
    rows = _records(project)
    for _ in range(records):
        files, key = next(rows)
        project.commit("factory-records", files, key=key)
    files, key = next(rows)
    project.git("update-ref", NEXT, project.commit("factory-records", files, key=key, move=False))
    return project.repo


def _records(project):
    """An endless row of records, each as its files and the key that signs it: a grant, then runs with their records."""
    import yaml
    from helpers.records_project import evidence_files, fixture

    def named(name, **changes):
        return yaml.safe_dump({**yaml.safe_load(fixture(name)), **changes}, sort_keys=False).encode("utf-8")

    for number in itertools.count(1):
        stamp, base = f"20261124T201503Z-{number:06x}", project.main
        order, run, evidence = f"WO-{stamp}", f"RUN-{stamp}", f"EV-{stamp}"
        file = {f"src/trusscalc/change_{number}.py": b"VALUE = 1\n"}
        change = project.commit("main", file, move=False)
        if number % 3:                                         # two of three runs are merged
            project.commit("main", file, parents=[base, change])
        if number % 30 == 1:
            yield {f"sessions/SES-{stamp}.yaml": named("grant.yaml", id=f"SES-{stamp}", session_key=_public_key(stamp))}, project.human
        yield {f"workorders/{order}.yaml": named("workorder.yaml", id=order, run=run, base_commit=base)}, project.factory
        yield {f"runs/{run}.yaml": named("run.yaml", id=run, work_order=order, implementation_commit=change)}, project.factory
        yield {**evidence_files(f"evidence/{evidence}"), f"evidence/{evidence}/evidence.yaml": named(
            "evidence.yaml", id=evidence, work_order=order, agent_run=run, implementation_commit=change, base_commit=base)}, project.factory
        if number % 6 == 0:
            covers = [{"kind": "change", "ref": "TASK-0001", "commit": change, "evidence": evidence}]
            yield {f"approvals/changes/{change}/APR-{stamp}.yaml": named("approval-change.yaml", id=f"APR-{stamp}", covers=covers)}, project.human


def _public_key(name: str) -> str:
    """A public key of the right form that belongs to nobody: the grants of the project are used by no session."""
    raw = b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + hashlib.sha256(name.encode("ascii")).digest()
    return f"ssh-ed25519 {base64.b64encode(raw).decode('ascii')}"


# -------------------------------------------------------------- one process

def answer_in_this_process(resource: str, repo: Path, cases: list[str]) -> dict[str, float]:
    """Ask the adapter of the server for the resource, once per case, and return the seconds of each."""
    from factory.center.adapters import LiveAdapter, RegistryAdapter
    adapter = RegistryAdapter() if resource == "portfolio" else LiveAdapter(repo)
    seconds = {}
    for case in cases:
        if case == "record":
            subprocess.run(["git", "-C", str(repo), "update-ref", "refs/heads/factory-records", NEXT], check=True)
        _mark(case)
        begun = time.perf_counter()
        answer = adapter.get(resource, project="trusscalc" if resource in ("project", "lifecycle", "network") else None)
        seconds[case] = time.perf_counter() - begun
        if answer["outcome"] not in ("done", "nothing_to_do") or (resource == "portfolio" and answer["data"]["errors"]):
            raise SystemExit(f"{resource}, {case}: {answer['error'] or answer['data']['errors']}")
    return seconds


def _mark(case: str) -> None:
    """In the round that counts, say in its log which case the processes from here on belong to."""
    if log := os.environ.get("MEASURE_LOAD_LOG"):
        with open(log, "a", encoding="ascii") as file:
            file.write(f"case {case}\n")


# --------------------------------------------------------------- the rounds

def one_round(source: Path, template: Path, resource: str, folder: Path, count: bool) -> dict[str, float]:
    """The four cases of a resource on a fresh copy of the project: their seconds, or the processes they start."""
    shutil.copytree(template, folder / "project")
    home = folder / "home"
    (home / ".factory").mkdir(parents=True)
    (home / ".factory" / "projects.toml").write_text(f"[[project]]\nfolder = {json.dumps(str(folder / 'project'))}\n", encoding="utf-8")
    environment = {**{name: value for name, value in os.environ.items() if not name.startswith("FACTORY_")},
                   "HOME": str(home), "USERPROFILE": str(home), "XDG_STATE_HOME": str(folder / "state"), "PYTHONPATH": str(source)}
    log = folder / "processes.log"
    if count:
        environment |= {"MEASURE_LOAD_LOG": str(log), "PATH": f"{_counting_programs(folder, log)}{os.pathsep}{os.environ['PATH']}"}
    found = {}
    for cases in (CASES[:3], CASES[3:]):
        done = subprocess.run([sys.executable, __file__, "--answer", resource, str(folder / "project"), *cases],
                              env=environment, stdout=subprocess.PIPE, text=True, check=True)
        found |= json.loads(done.stdout)
    return _processes(log) if count else found


def _counting_programs(folder: Path, log: Path) -> Path:
    """Scripts named as the programs that write one line and then run the real one."""
    programs = folder / "programs"
    programs.mkdir()
    for name in PROGRAMS:
        script = programs / name
        script.write_text(f'#!/bin/sh\necho {name} >> "{log}"\nexec "{shutil.which(name)}" "$@"\n', encoding="ascii")
        script.chmod(0o755)
    return programs


def _processes(log: Path) -> dict[str, Counter]:
    counted, case = {name: Counter() for name in CASES}, ""
    for line in log.read_text(encoding="ascii").splitlines():
        if line.startswith("case "):
            case = line[5:]
        elif case:
            counted[case][line] += 1
    return counted


def measure(sources: dict[str, Path], resources: list[str], records: int, rounds: int) -> None:
    with tempfile.TemporaryDirectory(prefix="factory-measure-", ignore_cleanup_errors=True) as tmp:
        template = make_project(Path(tmp) / "made", records)
        print(f"{records} records, {rounds} rounds, {os.cpu_count()} processors, load {_load()} before")
        print("| Source | Resource | Case | Median s | Least to most s | git | ssh-keygen |")
        print("| --- | --- | --- | --- | --- | --- | --- |")
        folders = (Path(tmp) / f"round-{number}" for number in itertools.count())

        def run(source: Path, resource: str, count: bool = False) -> dict:
            folder = next(folders)
            folder.mkdir()
            try:
                return one_round(source, template, resource, folder, count)
            finally:
                shutil.rmtree(folder, ignore_errors=True)

        for resource in resources:
            timed = {label: [] for label in sources}
            for _ in range(rounds):
                for label, source in sources.items():
                    timed[label].append(run(source, resource))
            for label, source in sources.items():
                counted = run(source, resource, count=True)
                for case in CASES:
                    seconds = [found[case] for found in timed[label]]
                    print(f"| {label} | {resource} | {case} | {statistics.median(seconds):.3f} | {min(seconds):.3f} to {max(seconds):.3f} "
                          f"| {counted[case]['git']} | {counted[case]['ssh-keygen']} |", flush=True)
        print(f"load {_load()} after")


def _load() -> str:
    return " ".join(f"{value:.1f}" for value in os.getloadavg()) if hasattr(os, "getloadavg") else "not known"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--records", type=int, default=900)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--source", action="append", default=[], metavar="NAME=FOLDER",
                        help="the folder src of a checkout to measure; several are compared in turn (default: this one)")
    parser.add_argument("--resource", action="append", choices=RESOURCES, help="only this one; may be given again (default: all)")
    parser.add_argument("--answer", nargs="+", help=argparse.SUPPRESS)          # the process that is measured
    options = parser.parse_args()
    if options.answer:
        resource, repo, *cases = options.answer
        print(json.dumps(answer_in_this_process(resource, Path(repo), cases)))
        return
    sources = dict(source.split("=", 1) for source in options.source) or {"this": str(ROOT / "src")}
    folders = {label: Path(folder).resolve() for label, folder in sources.items()}
    measure(folders, options.resource or list(RESOURCES), options.records, options.rounds)


if __name__ == "__main__":
    main()
