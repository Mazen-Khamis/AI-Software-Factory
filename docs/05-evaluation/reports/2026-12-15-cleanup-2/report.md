# Cleanup 2

## 1. Read first

- The contract keeps the General Manager's read-only proposals and the prepared dismissal command.
- Coverage now maps all six RC-015 requirements to their pytest markers.
- The Node archive pins below are copied from the unchanged Dockerfile.

## 2. Changes and use

Both frontends continue to show `factory gm dismiss PRP-…` for the user to run in a terminal.
Run `python tools/ai_use_log.py` to print the combined log as UTF-8.
The devcontainer passes `--init`. The Windows guide and work-package skill document
`docker run --init` so PID 1 reaps orphaned Git processes during the suite.

## 3. Contract decisions

Neither `POST /v0/utterances` nor `POST /v0/proposals/{proposal}/dismiss` has a handler
or an approved requirement. Removed both operations and the obsolete utterance
resource, fixtures and replay event. IR-027 and IR-028 still cover questions and
session decisions. Tests check the allowed operations and refusal of HTTP dismissal.

Kept `GET /v0/proposals` (RC-017, IR-034), all proposal fields including `utterance`,
the dismissed state, proposal fixtures and the proposal event. The mock index
already contained only the read case for proposals and no utterance case.
No frontend or server files changed. The suite rebuilds the assets for comparison.

## 4. Owner review

Node **24.14.0** in `.devcontainer/Dockerfile`. Compare the Linux tar.gz entries at
https://nodejs.org/dist/v24.14.0/SHASUMS256.txt

| Archive | SHA-256 |
| --- | --- |
| node-v24.14.0-linux-x64.tar.gz | `dbf5b8665dec15e59e6359a517fefb47b23fdb9152d8def975b9bca3dfc6d355` |
| node-v24.14.0-linux-arm64.tar.gz | `f44740cd218de8127f1c44c41510a3a740fa5c9c8d1cdce1c3bedada79f3cde7` |

The CR-005 regression simulates strict cp1252 in a Linux subprocess with an arrow in a log entry.
The Windows guide's hello-world and Alpine commands are separate isolation probes.
No repository script starts the agent image.

## 5. Checks

Full `python -m pytest --junitxml=reports/junit.xml` runs in the agent image with Docker init.

| Change | Result |
| --- | --- |
| Contract | 1874 passed, 15 skipped |
| Console | 1875 passed, 15 skipped |
| Coverage | 1875 passed, 15 skipped |
| Container startup (IR-043) | 1876 passed, 15 skipped |

Actionlint, protected files, gate generation, package and AI log checks exited 0.

## 6. Size

622 changed lines. Most deletions remove the unsupported OpenAPI operations,
the unused resource schema and its fixtures.
