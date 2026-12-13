# Terminal steps

Status: draft of a coding agent, for the owner's decision.

The proposed POST paths use the shared schemas in [future-api.md](future-api.md).
Run commands in the intended project. TASK, RUN and BLK stand for full identifiers.

| Today's command | Proposed path | Human key | Terminal dependency today |
| --- | --- | --- | --- |
| `factory intent TASK TEXT` | `/future/projects/{project}/intent` | No, recording | Run the CLI because the server has no handler. |
| `factory intent TASK --answers answers.md` | `/future/projects/{project}/answers` | No, recording | Save answers to a file and run the CLI. |
| `factory intent TASK --reject --reason TEXT` | `/future/projects/{project}/reject` | No, recording | Run the CLI because the server has no handler. |
| `factory approve task TASK --from draft/TASK` | `/future/projects/{project}/approve` | Yes, twice | Local signing and confirmation required. |
| `factory run TASK` | `/future/projects/{project}/run` | No, recording | Run the CLI because the server has no handler. |
| `factory approve change RUN` | `/future/projects/{project}/review` | Human outside a session | Outside a session the human signs locally. |
| `factory merge RUN` | `/future/projects/{project}/merge` | No, recording | Run the CLI because the server has no handler. |
| `factory decide BLK retry --note TEXT` | `/future/projects/{project}/decide` | Yes | Local signing and confirmation required. |
| `factory init` | `/future/projects/{project}/init` | Yes for owner commit | Local signing and confirmation required. |
| `factory projects add FOLDER` | `/future/projects/{project}/add` | No | Run the CLI because the server has no handler. |
| `factory projects remove ID` | `/future/projects/{project}/remove` | No | Run the CLI because the server has no handler. |
| `factory doctor` | `/future/projects/{project}/doctor` | No | Run the CLI because the server has no handler. |
| `factory session open` | `/future/projects/{project}/open` | Yes | Local signing and confirmation required. |
| `factory session close` | `/future/projects/{project}/close` | No, session | Run the CLI because the server has no handler. |
| `factory shipped --before COMMIT --factory COMMIT` | `/future/projects/{project}/shipped` | No | Run the CLI because the server has no handler. |

A separate local signer could display the exact project, change, digest and authority
in a trusted window and ask for confirmation outside the page. A compromised page
could substitute a target, replay requests or flood the signer. Bind each confirmation
to one immutable target and expire it after one use. Keep session creation in the
terminal under FR-174. Neither the page nor the server should receive a private key.
The preview signs nothing.
