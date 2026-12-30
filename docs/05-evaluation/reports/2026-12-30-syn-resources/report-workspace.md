# Report: Memory Graph, Agent Registry and Settings (FR-201, FR-203, FR-204, FR-161)

Package 4, part B, of the SYNAPT run, 30 Dec 2026, branch `wp/syn-resources-b`, started from `wp/syn-project-create` at 17d2770. Core and server only, no page.

## 1. Read first

1. Three new resources can be read: `/v0/memory` (and `/v0/projects/{project}/memory`), `/v0/agent-registry`, `/v0/settings`.
2. **"Propose a change" of an agent is not built.** The core has no operation that opens a draft change of the factory. The registry shows the file, the entry as it is now and the steps you type. FR-203 is met for reading only.
3. **The settings do not ask GitHub unless a session is open** that this server was started with. IR-025 forbids a reading route to call GitHub. Without such a session the login, the rules of the project and the comparison with `origin` say "not asked". They never say "missing" or "ok".
4. The memory shows restricted projects too, because it is your own view on this machine, as the portfolio is. No manager and no assistant can read it, and the public export does not hold it.
5. `factory doctor` changed: one more check (the login of `gh` and its scopes), a new option `--local`, and three more fields per check in `--json`.
6. The assistant is now an entry of `factory roles`, as ADR-0026 says. The catalog is still `src/factory/roles.py`; the `roles.yaml` of ADR-0026 is not built.

## 2. What was built

- **Memory.** Four kinds of nodes: project, requirement, decision on a blocker, finding of a review. Each has its words, its age and the file or record with the commit. A decision or finding hangs on the requirement of its task, everything else on its project. At most the newest 200 nodes of a kind; the rest is counted in `left_out`. Beside it: the requirements and the cost of the day and the month, per project and in total.
- **Agent registry.** The fields of `factory roles` unchanged. Beside them: the model and the setting that names it, the provider, the tools, and the use per model.
- **Settings.** Every check of `factory doctor`, and the registry, the sessions, the folder for new projects and the coding agent of each project. Doctor runs in a process of its own in the background. The route answers at once with the last look. A look is kept five minutes; `?refresh=1` starts a new one, at most every 15 seconds.
- **Parts.** `src/factory/application/parts.py` (one helper for both parts of the package) gives `available`, `no_data` or `unavailable` with a reason.

## 3. Decisions

- The three states of a part have no "planned". What is planned is `unavailable`, and the reason starts with "planned".
- Paths of projects are shown, as in the portfolio. The path of a key is not: under the server doctor says "the configured path". The terminal shows it as before.
- Under the server the human key is `not_visible`, not missing (SR-055). The process of doctor gets the path of the recording key, to see whether the file is there, and the word `set` in place of the assistant's key.
- What doctor finds under the server or with `--local` is not stored for the portfolio. It would replace your full result with a partial one.
- The registry names no variable of a credential. The settings do, because FR-204 asks for the providers "by the name of their key".
- The cost is an estimate. A run without a cost is counted in `without_estimate` and never as zero.
- The test of SR-059 lists the modules that may use what a manager keeps. `agent_use.py` reads the log of the tokens there, and `memory.py` uses it. Both joined the guarded list, so no check of the core and no gate may use them either. Please look at this line in `tests/unit/test_managers.py`.

## 4. What has no source yet, and what is uncertain

- **Skills** of an agent: none exists. `skills` is empty and its part is `unavailable`.
- **Use of the drafting agents**: no record holds it. It is in no cost, and the part `cost` says so.
- **Provider of the coding agent** and whether its key is there: the key is a secret on GitHub that cannot be read back. Both are said as not known.
- **Lessons** have no kind of their own; the factory records them as findings.
- The memory reads the records at each request. With many large projects it may need seconds. This was not measured.
- A look at many projects runs one after the other, up to two minutes each.
- Nothing was tried against the real GitHub, or with the page.

## 5. Checks

- **The whole unit suite did not pass on the final state.** It ran once: 146 failed, 3736 passed, 18 skipped. Two causes, both corrected: the server read `plans.sessions` too early (145 tests), and the assistant imported a module it may not import (1 test, a guard; the import was taken back, the guard is unchanged).
- The second whole run was stopped before it began, because the machine was short of memory. It has to be run once more before the merge.
- After the corrections the files of the failed tests were run again and pass, with the tests of the three resources, the contract, the command line and the server.
- The checks of the gate script, the packages and the actions of the page pass. The page was not built; its types are made from the schemas at the build.
- New tests: `tests/unit/test_workspace_resources.py` and `tests/unit/test_settings_resource.py`.

## 6. Size

Six new modules with 751 lines. Two new test files. Three schemas and 14 fixtures. `setup.py` grew from 257 to 300 lines; `doctor` itself is longer than the 30 lines of the rule, as it was before.
