# Report: the three CI failures of PR #74 (wp/b2-intent, RC-013)

Branch `wp/b2-intent`, one commit on top of df33d97 (the head the owner pushed as PR #74); its history is unchanged. 11 Dec 2026. Nothing pushed, nothing called on GitHub; tests only in the agent's container.

## 1. Read this first

1. **The cause:** my container runs covered `tests/unit` only. CI runs `python -m pytest` over `tests/`, which adds `tests/conformance` and `tests/security`. Three of their tests failed on df33d97; this commit fixes all three, and the whole suite was run as CI runs it (section 5).
2. **The core named a model and imported an adapter module.** `factory intent` now gets the model and the platform of the drafting job from the adapter registry, by the adapter the frame of the project names, as `factory run` gets the coding agent; `--model` only overrides. Nothing under `src/factory/` outside `adapters/` names an agent or a model any more.
3. **The script of the drafting job is inspected** like every other shipped script: the exclusion of the inspection is now the one file `agent_job.py`, not the folder. `draft_job.py` passes it: it names no agent and reaches the agent only through the workflow file.
4. **The rights document names the job `draft`** with exactly its permissions, its secret and its checkouts; the test knows that two jobs run an agent and hold the token in one step each.
5. **The log row is 93**, not 92: the branch `wp/b1-header-fix` (not merged) carries 92, and two rows with one number would be worse than a gap.

## 2. What changed

- `src/factory/adapters/__init__.py`: the registry gains `drafting_model(name)` and `drafting_platform(name, repo, executable, workflow=, title=)`, from a table beside the one of the adapters. `claude-code` drafts with its model through `GhPlatform`; `test` stands in for it in the tests, has the same model name (the job accepts only the form `claude-…`) and no platform (the tests bring a fake). `PlatformError` moves to `adapters/base.py` and is re-exported by the registry and by `claude_code`; nothing that imported it changes.
- `src/factory/draft.py`: no `DEFAULT_MODEL`; `start` takes the model. `src/factory/cli/commands.py`: `draft_platform` asks the registry; `_adapter_name(session, head)` reads the frame once for `run` and `intent`; `_run_draft_job` catches `factory.adapters.PlatformError`. `src/factory/cli/app.py`: `--model` has no default.
- `tests/conformance/test_core_boundary.py`: `AGENT_JOB` is the file `agent_job.py`; `core_modules()` excludes that file. The list of shipped code outside the inspection is unchanged: `agent_job.py` alone.
- `docs/04-engineering-process/rights-and-credentials.md`, section 2: the row of `factory-draft.yml` / `draft` and a bullet for it; the bullet of `agent` speaks of `agent` alone. `tests/security/test_rights.py`: five jobs; the two jobs that run an agent hold `CLAUDE_CODE_OAUTH_TOKEN` in the step `Run the agent` only, with `contents: read`, `actions: read`.
- Tests: `tests/unit/test_scripted_adapter.py` gains the test of the drafting entries of the registry (IR-001, CR-023); `tests/unit/test_intent.py` takes the model from the registry. `command-line.md` words `--model` accordingly.

## 3. Decisions

- **The exclusion of the inspection narrowed, not a second exception.** `draft_job.py` needs no exception: it names no agent and imports no adapter module. The brief offered either; inspecting it is the stronger reading, and the test's own assertion (exactly one file outside the inspection) stands.
- **The model is knowledge of the adapter, not of the frame.** Which model names exist is a fact about the agent product; the frame names the agent (ADR-0007) and the registry maps that name to its drafting model and platform. A model in the frame would change the record format `factory/frame/1` and the frame state of every project; left for the owner to decide (section 4).
- **One commit for three fixes.** The suite is green only with all three; a commit per fix would break "full suite green before every commit".

## 4. Open for the owner

1. Should the drafting model be a setting of the frame later (optional field, ADR-0016 names option D for a second model), or stay with the adapter and `--model`?
2. The report of the work package (`2026-12-11-b2-intent`) names `--model` with a default of the core in its open question 4; that is superseded by this change.

## 5. Checks, with their output

- Whole suite in the agent's container, as CI runs it (`.github/workflows/tests.yml`: `python -m pytest --junitxml=reports/junit.xml` from the root, with `addopts = "--strict-markers -m 'not integration'"` of `pyproject.toml`, so `tests/unit`, `tests/conformance` and `tests/security` without the integration tests): `1720 passed, 15 skipped, 42 deselected in 962.08s (0:16:02)`, exit 0, with the python of the devcontainer's venv on the path (the command is `PATH=/home/vscode/.venv/bin:$PATH python -m pytest --junitxml=reports/junit.xml`; the junit file was written).
- The three tests CI named, on this tree: `tests/conformance/test_core_boundary.py`, `tests/security/test_rights.py`: pass (part of `126 passed in 32.78s` with `test_intent.py` and `test_scripted_adapter.py`).
- `flake8 --select F` on the changed modules and tests: clean.
- `python -I tools/check_protected_files.py origin/main HEAD` on Windows after the commit: `protected-files: no finding.`
- No shipped file changed: actionlint, `make_gate_script.py --check` and `check_packages.py` are unaffected; `make_gate_script.py --check`: `ok`.

## 6. Diff size

12 files changed, 94 insertions(+), 38 deletions(-), this report and the log row aside.
