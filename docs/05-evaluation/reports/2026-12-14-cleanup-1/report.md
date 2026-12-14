# Cleanup 1

## 1. Read first

- Review the POST allowlist in `test_command_center_contract.py` against IR-025, IR-027 and IR-028.
- Compare the Node pins below with the upstream manifest.
- Review the RC-015 test mapping and the development container startup flag.

## 2. Changes and use

In either assistant, open **Prepare a change**, enter a new task ID and describe the change.
Copy the PowerShell command into the intended project or dismiss it locally.
Run `python tools/ai_use_log.py` for the combined UTF-8 table.
The six B.3 rows in coverage.md name the test modules carrying each requirement marker.
Start the test container with `docker run --init` so PID 1 reaps orphaned Git processes.

## 3. Decisions

No approved requirement asks for `POST /v0/utterances` or `POST /v0/proposals/{proposal}/dismiss`.
RC-009 reserves utterances for later. IR-027 covers typed questions and IR-028 covers
confirmed session decisions. Removed both unimplemented operations, their schema and fixture
references and the replay event. The mock case index contained neither operation.
Kept read-only proposals. Neither frontend had a caller, and there is no CLI for either
operation. For actionable text both now prepare `factory intent` (FR-179). Dismissal
clears the local draft. The server gained no handler or signing authority.

The devcontainer now passes `--init`. The two existing Docker examples in the Windows
guide probe isolation with hello-world and Alpine. No repository script launches the agent image.

## 4. Owner review

Unchanged `.devcontainer/Dockerfile` pins Node **24.14.0**.
Compare the Linux tar.gz entries at https://nodejs.org/dist/v24.14.0/SHASUMS256.txt

| Archive | SHA-256 |
| --- | --- |
| node-v24.14.0-linux-x64.tar.gz | `dbf5b8665dec15e59e6359a517fefb47b23fdb9152d8def975b9bca3dfc6d355` |
| node-v24.14.0-linux-arm64.tar.gz | `f44740cd218de8127f1c44c41510a3a740fa5c9c8d1cdce1c3bedada79f3cde7` |

The Windows console regression uses strict cp1252 in a subprocess. The CI runs used Linux.

## 5. Checks

`python -m pytest --junitxml=reports/junit.xml` in the agent image with Docker init.
The four implementation commits passed with 1,830, 1,831, 1,831 and 1,832 tests respectively,
15 skipped each. Actionlint, protected files, gate generation, package and AI log checks exited 0.
Vitest passed 51 cases. Chromium exercised both themes and frontends with zero writes.
The 16 local captures are in `C:\factory-handover\wp-cleanup-1-screens`.

## 6. Size

702 changed lines including built assets. Most deletions remove the two operations,
the unused schema and the corresponding fixtures.
