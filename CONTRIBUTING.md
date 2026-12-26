# Contributing

How a person changes this repository: setup, tests, branches, pull requests. For coding agents the rules are in [AGENTS.md](AGENTS.md); where the two differ for an agent, AGENTS.md wins. The full process is [development-workflow.md](docs/04-engineering-process/development-workflow.md); this page is the short form for a new contributor.

## Who does what

- **Contributors work through branches and pull requests only.** Nobody pushes to `main`. The owner of the repository merges.
- **Signing, approvals, keys and governance records stay with the owner.** A contributor never needs a key of the factory, never signs a record, never approves a requirement or a change, and does not edit `docs/02-requirements/approvals.md`, `docs/02-requirements/verification.md` or the acceptance of a decision record.
- **A review on GitHub is not an approval of the factory.** An approval of the factory is a signed record that only the owner makes, with the human key. A pull request review helps the owner decide; it changes no record.
- **A proposal authorises nothing.** A change request or a decision record with the status "proposed" is not a permission to build what it proposes. If your change needs something no approved requirement covers, say so in the pull request and build nothing for it.

## Setup

You need Git and Python 3.12 or later.

bash (Linux and macOS):

```bash
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
cd factory
python3 -m venv ../venv
. ../venv/bin/activate
python -m pip install -e ".[dev]"
factory serve --mock
```

cmd and PowerShell (Windows):

```shell
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
cd factory
python -m venv ..\venv
..\venv\Scripts\activate
python -m pip install -e ".[dev]"
factory serve --mock
```

If Windows does not let `activate` run in PowerShell, type `Set-ExecutionPolicy -Scope Process RemoteSigned` in that window first. The line with `activate` makes `python` and `factory` those of the virtual environment, in this terminal only; every command on this page assumes it, so run it again in each new terminal. With `-e` the installed package is your checkout: a changed file is used at once. The virtual environment lies beside the checkout, not in it, so that Git does not see it. After a pull that changes `pyproject.toml`, run the `pip install` line again; `python tools/check_packages.py` says whether that is needed.

**Dev container.** The supported environment is the dev container in `.devcontainer/`: Python 3.12 and the pinned tools (GitHub CLI, Gitleaks, actionlint). Open the folder in an editor that knows dev containers; the container installs the package by itself. CI builds the same container. The whole test suite is only promised to pass there; on Windows it is slow and a few tests are skipped.

No step of the setup needs a key, an account or a project. Do not put a key, a token or personal data into a file, a commit or a log.

## Tests

| What | Command | Time |
| --- | --- | --- |
| The whole unit suite | `python -m pytest` | in parallel on every core (pytest-xdist, `-n auto` in `pyproject.toml`): under 4 minutes on 12 cores, 16 minutes on one; `python -m pytest -p no:xdist` runs it serially |
| One file | `python -m pytest tests/unit/test_workspace.py` | seconds |
| The tests of the command center | `python -m pytest tests/unit/test_workspace.py tests/unit/test_command_center_server.py tests/unit/test_command_center_contract.py tests/unit/test_export.py tests/unit/test_packaging.py tests/unit/test_read_only_boundary.py` | about a minute |
| What CI checks besides | `python tools/check_packages.py` and `python tools/make_gate_script.py --check` | seconds |

The unit suite calls neither GitHub nor a model and needs no network. Every test carries a marker: `@pytest.mark.req("FR-164")` names the requirement it verifies, `@pytest.mark.support` says that it verifies none by itself; a test without a marker stops the run. The integration tests under `tests/integration/` run against a repository on GitHub with the owner's access; they are deselected by default, and a contributor does not run them.

The unit suite has no JavaScript runtime: the frontend has its own tests (`npm test` in `src/factory/center/next/`), and `tests/unit/test_next.py` rebuilds it in the container and compares every shipped byte (ADR-0017).

## Branches, commits, pull requests

1. **Branch** from the current `main`: `git checkout -b wp/<short-topic>`, for example `wp/mission-labels`.
2. **Small commits** with messages in English. The first line says what changed, in under about 70 characters; the body says why. No personal names, no keys. If Git asks who you are at the first commit, set a name and an address for this repository with `git config user.name "…"` and `git config user.email "…"`; GitHub offers an address that does not show your own.
3. **Green locally**: the tests that concern your change, and the whole suite before you ask for a review if you touched Python.
4. **Pull request** against `main`: `git push -u origin wp/<short-topic>`, then open the pull request on GitHub. Say what changed, which requirements it concerns, which tests you ran with their result, and what is open. CI runs the suite and the check of the protected files.
5. **The owner reviews and merges.** A change that touches a workflow under `.github/workflows/` gets a warning in CI and a closer look.

If the diff is over about 400 changed lines, say why or split it.

## Changing the frontend

The frontend of the command center is the React application under `src/factory/center/next/` (ADR-0017), built by Vite in the keyless container; its built files are committed. It is the part a new contributor can change without touching the core. It is still bound by the contract, by the security requirements and by review:

- **It only reads, but for the routes of the contract.** The frontend sends `GET` requests, the question of the assistant and the confirmed clicks of the routes of IR-028 and IR-035, which the core answers in a process of its own. No control approves, signs, merges or writes in the browser. A change may not add a writing route, a form that sends data elsewhere, or a privileged action.
- **It shows what the core delivers.** No status is computed in the browser. A value the core does not deliver is shown as "not available"; nothing is invented.
- **No new dependency** (a library, a font from another site, a build tool) beyond those ADR-0017 names and pins; a change of `package-lock.json` is a reviewed change.
- **A new field or a new resource** changes the contract in `docs/03-architecture/spec/command-center/` and needs a requirement; that is a change request for the owner, not a frontend change.

The handbook of the frontend is [src/factory/center/README.md](src/factory/center/README.md): how it is built, a worked example, the rules in full. The contract is [contract.md](docs/03-architecture/spec/command-center/contract.md), with its schemas and fixtures beside it.

## What not to touch without the owner

The core (`src/factory/` outside `center/next/`), the files shipped to a project (`src/factory/project_files/`), the workflows, the schemas, the requirements and the decision records. A pull request may propose a change there; say clearly that it does, and expect questions.
