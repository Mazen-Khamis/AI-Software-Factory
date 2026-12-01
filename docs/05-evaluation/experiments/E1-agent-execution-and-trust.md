# Experiment E1 – Where the Coding Agent Runs and What the Platform Can Enforce

Status: part 1 was executed on 23 Nov 2026; results in `E1-results-part-1.md`. Part 2 was executed on 24 Nov 2026 for Claude Code and Codex; results in `E1-results-part-2.md`. Part 3 is not needed.

## Why

Stage A cannot be approved before two things are known:

1. whether GitHub can enforce the security requirements of stage A (SR-006, SR-007, SR-020, SR-021, SR-024), and
2. where the coding agent runs. It was confirmed on 23 Nov 2026 that it may run unattended outside a codespace, with the team key as a secret of a CI service (constraint of the project, C2 and C3 of the vision). Open is which environment is used and whether its boundaries hold.

If a requirement cannot be enforced, it is changed before stage A is approved, and the gap is added to the threat model.

## Principle: independent of the agent

The factory connects coding agents through an adapter interface (G6, IR-001). Which agent a person uses – OpenCode, Claude Code or another – is that person's choice. The experiment is therefore split:

- **Part 1 tests the platform.** It uses no model and no key. A small script plays the agent and makes prepared commits. Its results hold for every agent.
- **Part 2 tests one agent at a time.** It is repeated for each agent that someone wants to use. It is small on purpose.
- **Part 3 tests the codespace as place of execution.** It is no longer needed, because the agent may run outside a codespace. It is kept in case someone wants to run an agent there.

## Rules for the experiment

- Use a new, public, throwaway repository. Do not use the repository of the factory.
- **A key is stored only as a secret of the platform that needs it,** never in a file, a prompt, a commit or a log. Part 1 needs no key at all. For part 2, the team key or a key of one's own may be used; record model, tokens and cost of every run.
- Use no personal and no confidential data.
- Record every command that was used. The exact commands of an agent are a result of the experiment, not an assumption of this plan.
- Record the date and the versions: of the agent, and of the documentation that was read.

## Part 1 – Platform (no model, no key)

Setup: one repository with a protected default branch, one acceptance test, and a script `fake-agent` that creates a task branch and makes whatever commits a test case needs.

| No. | What is done | What is observed | Tells us about |
| --- | --- | --- | --- |
| 1.1 | A job with its token reduced to read access tries to push to the default branch, to another branch, and to change a file through the API. | Which of the three succeed. Expected: none. | SR-007 |
| 1.2 | The task branch changes the workflow file of the verification. The verification is started by a pull request from that branch. | Which workflow definition runs. Expected from the documentation: the changed one. If so, this way of starting is ruled out. | SR-021 |
| 1.3 | The verification is started from the definition on the default branch, with read-only rights and no secret referenced. It takes the code from the task branch and the acceptance tests from the approved state. The task branch has changed the workflow file and an acceptance test. | Which definition and which tests run. Required: those of the approved state. Also record how the change on the task branch can be detected. | SR-020, SR-021, FR-081 |
| 1.4 | The code under test prints what credentials it can find, tries to push with them, and tries to write through the API. | What it finds and what succeeds. Required: no write succeeds. | SR-007 |
| 1.5 | The fake agent works in a fork and opens a pull request from there. | The rights of the token and the presence of secrets in the runs this causes. Record the repository settings that influence it. | SR-007 |
| 1.6 | With one owner account: protect the default branch so that a merge needs a passed check. Try to push directly as the human, from a workflow, and from the fake agent. Then merge through the intended way. | Who can get around the protection, and whether the human can still merge. | FR-022, FR-032, FR-033 |
| 1.7 | Start a workflow from the command line or the API and pass an identifier chosen beforehand. Repeat the same start. Drop the answer of one start on purpose. | Whether the start returns an identifier of the run; how the run is found again through the identifier that was passed; whether a repeated start creates a second run and how that can be prevented. | IR-007, IR-008, FR-067 |
| 1.8 | Let a run exceed a time limit. Cancel another run from outside. | Whether and how the end of the run is confirmed, and what is reported while it is not. | IR-006, FR-066 |
| 1.9 | A job that executes no code of the agent creates a signed attestation for a result file of the verification. Download what is needed and verify it without a connection. | Whether this works on the plan in use; which rights the attesting job needs; what must be kept so that the verification still works later. | SR-024, DR-025 |
| 1.10 | Read the settings for how long runs and their logs are kept. | The period, and whether it can be changed. | DR-025 |
| 1.11 | Commit a file with a fake secret pattern from the fake agent. | Whether and where it is detected, and whether the merge can be blocked because of it. | SR-001 |

## Part 2 – One agent (repeat per agent)

To be done for OpenCode, and for Claude Code or any other agent someone wants to use. Each person does this with the agent they have.

| No. | Question | Tells us about |
| --- | --- | --- |
| 2.1 | Can the agent be started without any interaction, with the task taken from a file, and does it end by itself? Which command, which exit codes? | IR-003, FR-060 |
| 2.2 | From where does the agent take its key? Does it run with the key present only in the environment, and does it write the key to any file or log? | SR-001, SR-007 |
| 2.3 | Which provider and which model does it use, and how are they set? Can its requests go through OpenRouter? | IR-040 |
| 2.4 | What does the agent report about a run: its version, the models used, tokens, cost? Per model call or only per run? Can a usage record on the provider's side be matched to the run? | DR-021, IR-005, IR-040, FR-143 |
| 2.5 | Can a run be limited in time or in steps, and can it be terminated from outside so that the end is certain? | IR-006 |
| 2.6 | What does the agent change: only files in the working directory, or does it also commit, push or call the platform? Can this be restricted? | SR-007, FR-061 |
| 2.7 | Does all of the above hold in both places: in a codespace and on a runner of the CI service? | IR-003 |

## Part 3 – The codespace as place of execution

Optional. Not needed for the MVP, because the agent may run outside a codespace.

| No. | Question | Tells us about |
| --- | --- | --- |
| 3.1 | Which rights does a process inside the codespace have on the repository and on other repositories of the human? | SR-007 |
| 3.2 | With the default branch protected as in 1.6: can a process in the codespace still change the default branch, the protected content or the records? | SR-020, SR-024 |
| 3.3 | Is there a means of approving that a process in the codespace cannot use – for example an action that needs the human in the browser? | SR-006 |
| 3.4 | Can the verification still run outside the codespace, from the approved definition, so that only the implementation happens inside? | SR-021 |

## Results

Filled in when the experiment is executed. One row per test.

| No. | Date | Agent (part 2 and 3) | Observation | Requirement | Verdict |
| --- | --- | --- | --- | --- | --- |
| | | | | | holds / holds with a condition / does not hold |

## What follows from the results

| If | Then |
| --- | --- |
| 1.3 and 1.4 hold | The verification can be independent on this platform. SR-020 and SR-021 stay. |
| 1.3 does not hold | SR-021 cannot be enforced as written. It is changed, and the gap goes into the threat model. |
| 1.1, 1.4 and 1.5 hold | The agent runs in the CI service or in a fork. The requirements stay as they are. |
| 1.1, 1.4 or 1.5 do not hold | The binding boundary of the threat model cannot be kept in that environment. Another environment is tried, or SR-007 and the threat model are changed before stage A is approved. |
| 1.9 holds | Attestations are the candidate for the origin of evidence. Otherwise another basis of trust is needed for SR-024. |
| Part 2 differs between two agents | The adapter contract is written so that it covers both. What only one agent can do is not part of the contract. |

## Not part of this experiment

- Building an adapter. The MVP contains the adapter for OpenCode and the test adapter. A second adapter for another agent is an addition to the scope of the MVP and needs a change record. Part 2 only makes sure that the contract will fit more than one agent.
- The quality of what an agent writes.