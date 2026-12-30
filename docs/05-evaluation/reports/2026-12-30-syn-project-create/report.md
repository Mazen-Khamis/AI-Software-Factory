# Report: Creating a Project With Its Repository (FR-200, SR-058)

Package 3 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-project-create`, started from `wp/syn-managers` at f25bce3.

## 1. Read first

1. `factory project create` works in the terminal, in full. It was tested with a replaced GitHub only. No real repository was created.
2. **One sentence of SR-058 is NOT met:** "with the session key where the owner's own configuration lists `project-create` for open projects". The command center creates no project. It checks its conditions, then says why, and gives the exact command for the terminal.
3. The reason: the factory refuses a project whose frame is not signed with the human key. A project made with a session key would be refused by the factory itself. Changing this changes the root of trust, and the brief does not name that. Section 2 has the places in the code and the text you would have to decide.
4. The level `local` is refused. ADR-0029 lists it, but SR-040 does not allow the factory to work on such a project.
5. You confirm more than once: once for the whole creation, then once for each change of `factory init`, as SR-048 demands.

## 2. The session key and the first frame

### What the code does today

| Place | What it does |
| --- | --- |
| `src/factory/project_setup.py`, `owner_problems`, lines 180 to 228 | finds the first commit that added the frame and verifies it. The signer must be the owner of the frame. If not: "the commit … that added the frame is not signed with the key of …" |
| the same function, lines 200 to 203 | the owner must be a principal `…@role-human`. A session key has a principal `…@role-session` and is not on the list of signers |
| `src/factory/project_setup.py`, `check_project`, line 476 | calls `owner_problems` in the check of a project |
| `src/factory/session.py`, `key_file`, line 195 | the key of a session lies in the state folder of one existing project (SR-050). A new project has no session |
| `src/factory/application/config.py`, line 216 | under `factory serve` there is no path of the human key (SR-055). The server does not even know the public half that the list of signers of a new project needs |

`test_frame_must_have_been_added_in_a_commit_signed_with_the_owners_key` shows the refusal for every key but the owner's. It existed before this package.

SR-047 says the same for the gate: it must refuse "every other owner change" signed with a session key.

### What you would have to decide

**Way A, which I recommend: the frame stays with the human key.** Only the words change.

- SR-058, new text: "Creating a project must be an action that needs approval, confirmed at the terminal and signed with the human key; the command center must show the exact command and create nothing; the core must use the owner's own GitHub login and never a role's, an agent's or a manager's; a manager may only prepare it."
- SR-058, test: "from the command center nothing is created and nothing is signed, whatever the configuration says; no role run and no manager process holds the GitHub login."
- FR-200: "from the command center" becomes "from the terminal, with the command the command center shows".
- ADR-0029, point 2: a new record replaces the part "In the browser only for an `open` project …".
- Code: `session_actions` in the configuration and the refusals that use it can go.

**Way B: a session key may sign a first frame.** All of these would change:

- SR-050: a session belongs to one project. It needs an exception for a project that does not exist yet, and a rule which session counts the signature.
- SR-047 and the gate: the first frame becomes an owner change that a session may sign.
- SR-023 and `owner_problems`: accept a first frame signed with a session key. The check must then find the grant, and the grant lies on the records branch of another project.
- SR-055 and `config.load`: the server must know the public half of the human key.
- ADR-0009, ADR-0013 and ADR-0022: they say what a session key signs. A new record must add to them.

Way B lets whoever holds a session key for one project name the owner of another one. I see no gain that is worth it: the creation happens rarely, and the command is one line to copy.

Nothing of signing, the owner check or the gate was changed.

## 3. What was built

| Part | What it does |
| --- | --- |
| `application/new_project.py` | what the person asked for, and what is there already; refuses what this command did not make |
| `application/project_create.py` | the five steps, the answer after a failure, the refusals for the command center |
| `project_init.py`, `setup.py` | `factory init` can take a README. Without one it works as before |
| `project_publish.clone` | clones a new repository |
| `verification.py` | two calls of GitHub: create a repository, list its branches |
| `actions.py` | the entry `project-create`: approval required, prepared by the General Manager only |
| `center/routes.py` | one condition: an action that names no project and no run goes to the core without a project |
| contract | one route, four mock answers, one schema of the command |

## 4. The five steps

| Step | What it does |
| --- | --- |
| `repository` | creates it on GitHub, in the account `gh` is signed in to; public if `open`, private if `restricted` |
| `clone` | clones it into `projects_folder` |
| `init` | writes the files, the frame and the README; one signed commit |
| `push` | pushes `main` and the records branch, then sets the rules of the repository |
| `register` | adds the project to the registry |

`init` and `push` are one run of the existing `factory init`. No second init was written.

The rule of `main` cannot be set yet: GitHub knows the two checks only after they ran once. This is so after every `factory init`. The answer names it in `waiting`, with what to do. The project is registered all the same.

## 5. A step that fails

The answer names the step, the reason and what exists. The next command is the same one. It goes on from there.

What is done is read from GitHub, the clone and the registry. Only one thing is remembered: which repository this command made. It is in `%USERPROFILE%\.factory\created-projects\NAME.json`, with the number GitHub gave the repository.

- The file is written before GitHub is asked. If it cannot be written, no repository is created.
- If GitHub's answer is lost, the file has no number. Then the repository counts as ours only if it is empty and has the description and the visibility that were asked for.
- Any other repository of this name is refused with `repository_taken`. A folder that is no clone of our repository is refused with `folder_taken`.
- Another confidentiality than in the first attempt is refused with `another_visibility`.

Nothing is ever deleted, on GitHub or on the machine.

## 6. How to try it safely

Steps 1 to 3 create nothing.

1. Write this into `config.toml`, above the first line in `[ ]`. The folder must exist.

   ```
   projects_folder = 'C:\work\projects'
   ```

2. See what the command center would answer:

   ```
   factory project create plates --confidentiality open --description="Checks steel plates." --session
   ```

   It refuses with `not_in_configuration`. With `session_actions = ["project-create"]` in the same file it refuses with `no_session` or `frame_needs_human_key`.

3. Run it without `--session` and answer the first question with `n`. You see name, visibility, account and folder. The command reads from GitHub and creates nothing.
4. To create a real one, answer `y`. Use a name you do not need later, because the factory never deletes the repository. Take `open` for the first try (section 9, point 1).

`factory serve --mock` shows the prepared action after "I want to create a project."

## 7. For the dialog of package 8

- Route: `POST /v0/new-projects/{name}/{confidentiality}`, body `{"description": …}`, at most 2,000 characters. In `actions.ts`: `project-create`, with the identifiers `name` and `confidentiality` and the field `description`.
- Today the answer is always a refusal. The reason is in `error.code` and `error.text`, the command in `next.command`, on Windows also in `next.powershell` where that form differs. The dialog should show the command to copy and not call it an error of the page.
- The answer comes at once. It is not a job.
- No extra read is needed: the route changes nothing, so the page can ask it. It counts with the five operations per minute. The projects folder is a path of the owner; the page does not get it.
- The dialog must say before the confirmation that an open project shows its description to everybody.
- Mock cases: `normal`, `refused`, `failed`, `error`. Without `?case=` the mock refuses with `frame_needs_human_key`, as the core does; `normal` is the answer of the terminal.

## 8. Decisions

1. The description becomes the README, because GitHub's own field holds 350 characters. It is one paragraph: a line break cannot be in a command to copy.
2. The name is also the folder and the project, so names that Windows keeps for itself (`con`, `com1`) are refused.
3. `--agent` can be left out while there is only one adapter beside the test adapter.
4. Everything that would stop a later step is looked at before the first one: the keys, the signing key on GitHub, the registry, the folder.
5. The text before the confirmation is shown also with `--json`. Otherwise the person would confirm without seeing it.
6. The session that counts for the check of the page is any open session of a registered project. A new project has none.
7. In the generated `actions.ts` the entry is one, not one per confidentiality.

## 9. Open

1. Not tried against the real GitHub. On a free account, GitHub may refuse rulesets for a private repository. Then a `restricted` project stops at `push`, with the reason, and is not registered.
2. The account is always the one of `gh`. An organisation is an open point of ADR-0029.
3. The Operations Manager of a new project needs nothing: it works for every registered project.
4. `project-create` has no control on the page yet. It is in `WAITS_FOR_ITS_PAGE`.
5. If the description is changed between two attempts, the text on GitHub stays that of the first one.
6. The core cannot tell the owner's `gh` login from another one. It shows the account before you confirm.

## 10. Checks

In the agent's own container.

| Check | Result |
| --- | --- |
| whole unit suite | 3848 passed, 18 skipped, 0 failed, in 10 min 4 s. A first run had one failure: the public export has a list of all commands and did not know `project`. Corrected, then the whole suite ran again |
| `test_project_create.py` | 55 passed, in the suite |
| page tests (`npx vitest run`) | 340 passed, 9 files |
| `tsc --noEmit`, `npm run build` | no error |
| `make_page_actions.py --check` | ok |
| `make_gate_script.py --check` | ok |
| `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding, exit code 0, run on the commit of the code |
| `actionlint` | not run; no workflow changed |

The tests ran on Linux. The Windows cases (a file that cannot be written, the quotes of the command) are simulated.

## 11. Size

40 files, about 1,500 lines added and 50 removed, without this report and the AI use log: 490 are the contract, its fixtures and schemas, 500 are tests, and 510 are code of the core, the command, the page and the tools. This is over 400. The steps cannot be delivered in halves: a creation without its attempt after a failure would leave something half made.
