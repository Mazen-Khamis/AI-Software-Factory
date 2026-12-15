# Report: robustness of role output (wp/b5-role-output-robustness)

One branch from `main`, one draft pull request with the base `main`, four commits (the package, this report, its link, and the change the review of #116 asked for), green on the whole suite in the agent's own container started with `docker run --init`. Nothing is marked ready, approved or merged; no accepted record, no workflow file and no project repository was touched; no model was called and no key appears anywhere.

The cause of the live findings, as far as the code shows it: the HTTP role adapter read the model's text with `json.loads` alone. A reviewing model on the Anthropic API, which has no JSON mode, answers inside a code fence or after a sentence; the parse gave an empty object, the verdict `None`, and the role run failed although the model had answered (the four `RR-…` failures). The one `record_invalid` refusal came from a finding path that passed the diff check in the core but not the pattern of the review record; the core had written nothing but then raised the refusal from a deleted temp file through `plan run`. The raw text of those five answers was not kept, so the forms below are the realistic ones, each a fixture of a test.

## 1. Read first

1. **A review failing never stops `factory plan run` any more.** The task waits for the human with the reason; the other tasks go on. The `Next:` line is `factory plan run PLN-…` again, which retries the review, and the step says that `factory approve change RUN-…` decides without it. No line names a temp file.
2. **The raw answer of every failed role run is kept** at `%USERPROFILE%\.factory\role-outputs\RR-….txt` (unsigned, never committed, named by the step of `plan run` and by `factory plan status`). Read these first when a role fails again: they hold both the first answer and the corrected one, each under the problem it had.
3. **Check the credential names before the next live run:** `factory doctor` now has one line per configured role, `credential of the Reviewer (FACTORY_REVIEWER_KEY, value not shown)`, and `plan run` refuses before any run starts (`role_credential_missing`, exit 3) when the variable is not set in this process; the message says that a window opened before the variable was set does not see it.
4. **The price table moved and grew.** `src/factory/model-prices.json` holds `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5` at the list prices of 15 Dec 2026 (USD per million tokens: 0.10/0.50, 2/10, 4/20); the assistant of the command center reads the same file. A role run on a model without a row records `estimated_cost_usd: not reported` and the step says `cost not estimated: no list price for the model …`; nothing guesses 0.
5. **One structural fix on the side:** `factory.role_runs` could not be imported on its own (a cycle through `factory.cli.output`, noted in the report of #115). The secret pattern now lives in `factory.secret_forms`; `python -c "import factory.role_runs"` works.

## 2. What was built and how to run it

| Item | What | Where |
| --- | --- | --- |
| 1 | Tolerant reading, strict meaning: the first code fence that holds one object with the required field (`verdict` for a review, `ranked` for the General Manager; ```` ```yaml ````, ```` ```json ````, bare fence), else the whole text as JSON or YAML, else the text between the outermost braces, else the YAML from the first `verdict:` or `findings:` line; an object without the field is passed over, so prose before a colon (`Looking at the diff:` reads as YAML) and a fence that quotes the diff do not win over the answer (the review of #116, 16 Dec 2026); the verdict `OK`, `Changes requested`, `changes-requested` in any case; a severity in any case. Any other verdict, severity or path still fails the role run | `src/factory/role_output.py` (`read_document`, `verdict_of`, `conform`), `adapters/http_role.py` |
| 2 | Finding paths as the diff spells them: backslashes to slashes, `./` stripped, an absolute path inside the checkout made relative, a trailing `:12`, `:12-20`, `#L12`, `#L12-L20` dropped (the review record has no line field; see decision 3), `None`, `N/A`, `` and `-` read as `none`. A path still outside the diff fails that role run only | `role_output.path_of`, `role_runs.RoleRunner._ask` |
| 3 | One corrective retry per role run: the problem goes back to the same model as a third message after its own answer (`CORRECTION`); the usage of both calls is one role run (`turns: 2`, tokens and estimate added) and counts toward the budget; after that the role run fails | `role_runs.RoleRunner._ask`, `role_output.summed_usage`, `http_role._message` |
| 4 | `plan run` goes on: a failed role run, a refused role and a review record that does not conform (checked with `records.form_problem` before anything is written) make the task wait with the reason; `RecordError` from a role run is caught beside `RoleRefused` | `role_runs.RoleRunner._record`, `commands._perform_role` |
| 5 | The raw answers kept at `%USERPROFILE%\.factory\role-outputs\<RR-id>.txt`; the reason in the step and in `plan status` names the file (`failed_role_runs` in `plan status --json`, with `kept: null` when the file is not on this machine); a file Windows will not write is said instead and stops nothing | `role_output.keep`, `kept_sentence`, `commands._failed_role_runs` |
| 6 | Next lines: after a failed or refused review `Next: factory plan run PLN-…`; one yellow line per run: `RUN-…: factory plan run PLN-… again retries the review; factory approve change RUN-… decides without it` | `commands.plan_run` |
| 7 | Preflight: `doctor` checks the credential of every `[roles.<role>]` table; `plan run` checks every reviewing role of the team before the first look and refuses with `role_credential_missing`; the value is read and never shown | `role_runs.read_credential`, `credential_problem`, `commands._role_credential_checks`, `_role_credentials_present` |
| 8 | Cost: `estimated_cost_usd` and `usage.models` (`{model_reported: tokens}`) from the reported tokens at the list price; every review step ends with `estimated cost 0.0123 USD` or `cost not estimated: no list price for the model …` | `use.estimate_cost`, `use.cost_text`, `model-prices.json` |

Run: `factory plan run PLN-…` on a plan with a configured Reviewer; `factory plan status PLN-…` after a failed review; `factory doctor` with a `[roles.reviewer]` table. Tests: `python -m pytest tests/unit/test_role_output.py tests/unit/test_roles.py tests/unit/test_reviewer.py` (fixtures: fenced YAML, fenced JSON, prose then YAML, prose around a fence and around braces, Windows line endings, prose with a colon and no fence, a quoted YAML or JSON fence before the answer fence, an object without `verdict`, `OK`, `Changes requested`, a Windows path, an absolute path, `path:12`, `path#L12-L20`, garbage; the retry with the test role adapter; a plan run that goes on after a role output fails twice and after a `RecordError`; the preflight with a missing variable in `plan run` and `doctor`; the cost estimate of Opus and Sonnet and the budget count of a role run with its retry; a kept file another program holds).

## 3. Decisions taken

1. **Reading is in the adapter, conforming in the runner.** The HTTP adapter turns text into data (`read_document`) and keeps the text; the runner spells the verdict and the paths as the record wants them (`conform`) and then applies the unchanged strict check. The test role adapter goes through the same conforming, so the scripted tests cover the runner's side.
2. **The retry is one role run, not two.** One `RR-…` record with `turns: 2` and the usage of both calls added. Two records for one review would double the count of role runs in `plan status` and in the budget proposals of the General Manager.
3. **The line of a finding is dropped, not kept.** The review record (`factory/review/1`) has no field for it, and adding one would change a record format and the contract of the command center in a robustness package. The text of the finding still says where.
4. **The budget is not checked again before the retry.** The first call was within the budget; the retry is one more call of the same role run, whose usage the next role run sees. A check between the two calls would leave a role run half done.
5. **The preflight skips what the role run refuses better:** a role without a table (the role run names what to set), a credential that names the owner's keys (SR-053, refused with its own message) and the test provider. It checks only that a configured credential of a real provider gives this process a key.
6. **`doctor` checks every configured role, `plan run` only the team.** `doctor` has no plan; the tables of `config.toml` are what it can read. A failed line is MISSING, not a warning: the next `plan run` would refuse.
7. **The price table left the assistant's data file** for `src/factory/model-prices.json` beside `factory.use`, read by the assistant and the role adapter alike, so that one place holds the prices (the owner's "same price table"). The agent's runs keep the estimate of their tool; nothing here re-prices them.
8. **`plan status --json` gains `failed_role_runs`; `plan list` and the command center do not.** The contract of the center (`plans.schema.json`) forbids unknown fields in an attempt row; a change there is a package of its own. The CLI schema is regenerated.
9. **The reason in the record stays the problem alone.** The path of the kept file is in the step, the table and `plan status`, not in the role run record: a local path of the owner's machine does not belong on the records branch.
10. **Windows line endings:** every file this package touched is LF in the index (`git ls-files --eol`); the Python edits of the session first wrote CRLF, which was undone before the commit.

## 4. Uncertain or not done

- **The review of #116 (16 Dec 2026) is built:** `read_document(text, required)` returns the first candidate object that holds the required field, else None; the two cases of the review are fixtures (section 2, item 1).

- **The exact text of the five live answers is unknown.** The forms in the tests are the realistic ones; a real answer could still be outside them (for example two objects with `verdict` in one answer: the first wins). The kept files now make the next such case readable.
- **The `record_invalid` of the acceptance** is explained only as far as the code shows: a path that passed the diff check and failed the pattern of the record. Which path it was cannot be read from the deleted temp file; the form check before writing and the catch in `plan run` cover it either way.
- **The General Manager (`gm run`) is unchanged:** its ranking is read with the same tolerant `read_document`, but it has no retry, no kept file and no preflight; its cost is estimated at the list price now where the model has one.
- **The OpenAI adapter** keeps `response_format: json_object`; the tolerant reading applies to it too but was not the failing case.
- **No live request** was made; every test uses the test role adapter or a fake of `send`.

## 5. Checks (agent's own container from `.devcontainer/Dockerfile`, started with `docker run --init`)

| Check | Output |
| --- | --- |
| Whole suite, in two halves because the container is short of memory for twelve workers (`python -m pytest <tests/unit/test_[a-m]*.py> -n 6`, then `<tests/unit/test_[n-z]*.py> tests/browser tests/conformance tests/security -n 6`) | commit of the package: `1018 passed, 6 skipped in 182.93s` and `912 passed, 9 skipped in 199.80s`: 1930 passed, 15 skipped, 0 failed; commit of the review change: `1018 passed, 6 skipped in 195.39s` and `918 passed, 9 skipped in 194.90s`: 1936 passed, 15 skipped, 0 failed |
| `actionlint .github/workflows/*.yml` | ok, no finding |
| `python tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0 |
| `python tools/make_gate_script.py --check` | ok |
| `python tools/check_packages.py` | ok |
| `python tools/ai_use_log.py` | prints the log with the new file, no field missing |
| `python -c "import factory.role_runs"` | imports, standalone |

## 6. Diff size

`git diff --stat origin/main` at the commit of the package: 23 files changed, 749 insertions(+), 88 deletions(-); at the commit of the review change: 25 files changed, 832 insertions(+), 88 deletions(-). Of them about 300 lines are tests and 60 the two specification paragraphs and the AI use log; the code itself is about 290 lines added and 85 removed, under the limit of about 400 when the tests are set aside. Pull request: https://github.com/Mazen-Khamis/AI-Software-Factory/pull/116 (draft, base `main`).
