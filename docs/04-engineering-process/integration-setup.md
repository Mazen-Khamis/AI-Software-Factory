# Setting Up the Integration Repository

Status: Draft 2, 25 Nov 2026. Steps for the owner to prepare `factory-stage-a-integration` (plan of stage A, decision 1), so that the verification of a task branch can be tried on the real platform and the integration tests of [github-and-ci.md](../03-architecture/spec/github-and-ci.md), section 12, can run. Written with work package 08.

Nothing in this file has been run on GitHub yet. The commands were written from the specification and from the help texts of `gh` 2.102.0; the first run through these steps is their test. Where a step does not work as written, the step is wrong, not the reader.

What these steps do not set up: the rulesets and the event policy of section 7 of the specification, and `approval-gate`. They belong to later work packages. Without them, nothing stops a merge in this repository; do not merge the pull requests these steps create.

## 0. What you need

- `gh` 2.102.0 or later, logged in with your account (`gh auth status`), and the devcontainer of the factory or a Python 3.12 environment with the factory installed (`python -m pip install -e ".[dev]"`).
- A local clone of `factory-stage-a-integration`, called `<integration>` below, with `origin` pointing to GitHub and an empty or fresh `main`.
- Two SSH keys of type ed25519: your human key, with a passphrase and not held by a key agent (ADR-0005), and a recording key for the factory. Called `<human key>` and `<recording key>` below; each has a `.pub` file next to it.
- The repository should be public. To my knowledge, artifact attestations in a private repository need a GitHub Enterprise Cloud plan; check GitHub's documentation on artifact attestations before you rely on this either way. The project contains only synthetic data.

## 1. The files

Copy these files into `<integration>`, keeping the paths:

| From this repository | To `<integration>` |
| --- | --- |
| `src/factory/project_files/.github/workflows/verify-trusted.yml` | `.github/workflows/verify-trusted.yml` |
| `src/factory/project_files/.factory/verify/make_result.py` | `.factory/verify/make_result.py` |
| `tests/integration/project/.factory/frame.yaml` | `.factory/frame.yaml` |
| `tests/integration/project/pyproject.toml` | `pyproject.toml` |
| `tests/integration/project/src/hello/__init__.py` | `src/hello/__init__.py` |
| `tests/integration/project/requirements/REQ-0001.yaml` | `requirements/REQ-0001.yaml` |
| `tests/integration/project/tasks/TASK-0001.yaml` | `tasks/TASK-0001.yaml` |
| `tests/integration/project/tests/acceptance/test_hello.py` | `tests/acceptance/test_hello.py` |

Then write `<integration>/.factory/allowed_signers` yourself, with exactly two lines, each a principal and the content of a `.pub` file (key type and key, without the comment):

```
owner@role-human ssh-ed25519 AAAA…your human public key…
factory@role-factory ssh-ed25519 AAAA…the public recording key…
```

The frame names `owner@role-human` as owner and only approver, the adapter `test`, and the level `open`.

## 2. Check the encoding on Windows

Every file must be UTF-8 without a byte order mark and with LF line endings; the loader of the factory refuses anything else. Editors and `git` on Windows change both easily. In `<integration>`, before the commit:

```
git config core.autocrlf false
git add --all
git ls-files --eol
```

Every line of the output must start with `i/lf`. A line with `i/crlf` or `i/mixed` names a file to fix. For the byte order mark:

```
python -c "import pathlib,subprocess; bad=[p for p in subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split() if pathlib.Path(p).read_bytes().startswith(b'\xef\xbb\xbf')]; print(bad or 'no byte order mark')"
```

In PowerShell, write a file without a mark and with LF like this, not with `Out-File` or `>`:

```
[System.IO.File]::WriteAllText("$PWD\.factory\allowed_signers", "owner@role-human ssh-ed25519 AAAA…`nfactory@role-factory ssh-ed25519 AAAA…`n", (New-Object System.Text.UTF8Encoding $false))
```

## 3. One commit on `main`, signed with the human key

```
git -c gpg.format=ssh -c user.signingkey=<human key> commit -S -m "Set up the integration project of the AI Software Factory"
git push origin main
```

`ssh-keygen` asks for the passphrase of the human key. Check the signature with the list you just committed:

```
git -c gpg.format=ssh -c gpg.ssh.allowedSignersFile=.factory/allowed_signers verify-commit HEAD
```

It must print `Good "git" signature for owner@role-human`.

## 4. The records branch

Creating it is a command of a later work package. Until then, by hand, with the recording key:

```
git switch --orphan factory-records
git rm -rf --cached . 2>NUL
echo Records of the AI Software Factory. Written only by the factory; never changed.> README.md
git add README.md
git -c gpg.format=ssh -c user.signingkey=<recording key> -c user.name=factory -c user.email=factory@role-factory commit -S -m "Start the records branch"
git push origin factory-records
git switch main
```

The first commit of this branch must add only `README.md`. Check that `README.md` is `i/lf` as in step 2 before the commit; `echo` in `cmd` writes CRLF, which is harmless for this one file but untidy.

## 5. Approve the states, with the human key

Run this in the environment of the factory, from `<integration>`. It writes one approval of the current states of `TASK-0001` and pushes the records branch. The passphrase of the human key is asked for once.

```python
# approve.py — run as: python approve.py <human key>
import sys, tempfile, pathlib, subprocess, yaml
from datetime import datetime, timezone
from factory.records import new_record_id
from factory.records_branch import RecordsBranch
from factory.status import current_states

repo, task = ".", "TASK-0001"
main = subprocess.run(["git", "rev-parse", "refs/heads/main"], capture_output=True, text=True, check=True).stdout.strip()
records = RecordsBranch(repo)
states = current_states(repo, main, task)
now = datetime.now(timezone.utc)
approval = {
    "schema": "factory/approval/1",
    "id": new_record_id("APR", [r.id for r in records.read_records()], now),
    "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "by": "owner@role-human",
    "covers": [{"kind": k, "ref": states.refs()[k], "state": s} for k, s in states.as_dict().items()],
    "note": "Approval for the integration tests.",
}
with tempfile.TemporaryDirectory() as tmp:
    file = pathlib.Path(tmp) / "approval.yaml"
    file.write_bytes(yaml.safe_dump(approval, sort_keys=False).encode("utf-8"))
    print("approved in commit", records.write_record(file, f"approvals/states/{approval['id']}.yaml", sys.argv[1]))
records.push_records("origin")
```

Read the four states it approves before you run it: the approval is your statement that these files are what you want implemented and tested.

## 6. Run one task with the test adapter

The test adapter makes no model call. Its prepared change adds one text file under `src/hello/`; the acceptance test of the project passes with and without it. From `<integration>`:

```python
# run_task.py — run as: python run_task.py <recording key> <owner>/factory-stage-a-integration
import subprocess, sys, time
from factory.adapters import get_adapter
from factory.records_branch import RecordsBranch
from factory.runs import RunController, StartedRun
from factory.verification import GhCli, Verification

key, name = sys.argv[1], sys.argv[2]
repo = "."
main = subprocess.run(["git", "rev-parse", "refs/heads/main"], capture_output=True, text=True, check=True).stdout.strip()
records = RecordsBranch(repo)
adapter = get_adapter("test", default_scenario="success", run_minutes=0)
controller = RunController(repo, records, adapter, key)

started = controller.start_task("TASK-0001", main)
print(started)
if not isinstance(started, StartedRun):
    sys.exit(1)
step = controller.advance(started.run_id)          # checks the package, pushes the task branch, writes the run record
print(step)
records.push_records("origin", signing_key=key)

verification = Verification(repo, records, GhCli(name), key)
while True:                                         # opens the pull request, then waits for verify-trusted
    step = verification.advance(started.run_id)
    print(step)
    if not step.action.startswith("waiting"):
        break
    time.sleep(30)
records.push_records("origin", signing_key=key)
```

What should happen: a branch `factory/TASK-0001/RUN-…` with one commit appears on GitHub; a pull request is opened; the workflow `verify-trusted` runs with the run name `verify-trusted pr-<number> <commit>`; its job `attest` signs `result.json`; the script prints `evidence written: passed`, and `evidence/EV-…/` with four files is on `factory-records`.

If the script prints `blocker written: …` instead, read the blocker on `factory-records` (`blockers/BLK-….yaml`); its text says which check failed. A start after a blocker needs a decision record; step 9 has a script for it.

Do not merge the pull request: the merge belongs to a later work package and its rules are not in place.

## 7. Record a bundle for the offline test

The unit test `test_recorded_evidence_verifies_offline_with_the_real_gh` is skipped until a real evidence folder is stored in this repository. After step 6 succeeded, copy the four files of `evidence/EV-…/` from `factory-records` of `<integration>` into `tests/fixtures/evidence/recorded/` of the factory repository, on a branch of a work package, and tell the coding agent to switch the test on. The files contain no secret: a result file, a public attestation bundle and a public trusted root.

## 8. Run the integration tests

In the environment of the factory, from the factory repository:

```
set FACTORY_INTEGRATION_REPO=<integration>
set FACTORY_RECORDING_KEY=<recording key>
python -m pytest -m integration tests/integration
```

(`export` instead of `set` in a POSIX shell.) They are never run by the CI of the factory. They only look: they open the pull request of the latest completed run if it is not open, and write no record.

| Test | Shows | Needs |
| --- | --- | --- |
| GC-02 | the result of `verify-trusted` is retrieved and verified | step 6 |
| GC-14 | the run is found by its run name; another pull request or head is not matched | step 6 |
| GC-03 | the attestation is refused for another workflow, another repository, another run or attempt | step 6 |
| GC-04 | a failed attempt followed by a passed re-run gives no passed evidence | see below |

For GC-04 a verification must fail once and pass on a re-run. One way: run step 6 for a task whose acceptance test fails only sometimes, or make the first attempt fail from outside (cancel it in the GitHub interface while it runs) and then choose "Re-run all jobs". Then set `FACTORY_INTEGRATION_RUN` to the identifier of that agent run (`RUN-…`). Until such a run exists, the test is skipped and says so.

## 9. Decide on a blocker, with the human key

A task with an open blocker is not started again until a decision record names the blocker (FR-066). There is no command for this yet. Until there is, this script writes the decision: `retry` allows a new start; `abandon` allows one only after a new approval of the states. Like an approval, a decision is yours alone: run it yourself, from `<integration>`, in the environment of the factory. The passphrase of the human key is asked for once.

Find the blocker first. Its file is on `factory-records` under `blockers/`, and its name is its identifier:

```
git fetch origin
git ls-tree --name-only origin/factory-records blockers/
git show origin/factory-records:blockers/<BLK-…>.yaml
```

```python
# decide.py — run as: python decide.py <human key> <blocker id> retry|abandon "<reason>"
import sys, tempfile, pathlib, yaml
from datetime import datetime, timezone
from factory.records import new_record_id
from factory.records_branch import RecordsBranch

key, blocker_id, decision, reason = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
if decision not in ("retry", "abandon"):
    sys.exit("the decision must be retry or abandon")
records = RecordsBranch(".")
found = records.read_records()
blockers = [r for r in found if r.kind == "blocker" and r.id == blocker_id]
if not blockers:
    sys.exit(f"no blocker {blocker_id} on the records branch")
if any(r.kind == "decision" and r.data["blocker"] == blocker_id for r in found):
    sys.exit(f"the blocker {blocker_id} has a decision already")
blocker = blockers[0].data
print("blocker:", blocker["reason"]["code"], "-", blocker["reason"]["text"])
print("affects:", blocker["affects"])
now = datetime.now(timezone.utc)
record = {
    "schema": "factory/decision/1",
    "id": new_record_id("DEC", [r.id for r in found], now),
    "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "by": "owner@role-human",
    "blocker": blocker_id,
    "decision": decision,
    "reason": reason,
}
with tempfile.TemporaryDirectory() as tmp:
    file = pathlib.Path(tmp) / "decision.yaml"
    file.write_bytes(yaml.safe_dump(record, sort_keys=False).encode("utf-8"))
    print("decided in commit", records.write_record(file, f"decisions/{record['id']}.yaml", key))
records.push_records("origin")
```

The script refuses a blocker that does not exist and one that has a decision already. The blocker record itself is never changed.

A run whose verification never produced a result has no blocker yet: it waits. It gets its blocker when `verify-trusted` has run for its pull request, for example after the pull request was closed and opened again, and the verification of step 6 was asked once more (`Verification(...).advance(<run id>)`). Only then is there something to decide on.

## Open

- Whether `gh attestation verify` reports the fields of the certificate under the names the core reads (`subjectAlternativeName`, `sourceRepositoryIdentifier`, `runInvocationURI`, `runnerEnvironment`). If one differs, GC-02 fails with a message that names the field.
- Whether the artifact of the latest attempt is the one the API lists for a run that was re-run.
- Whether `pull_request_target` starts `verify-trusted` for a pull request the owner's own login opened through the API. E1 saw it for pull requests opened in the browser.
