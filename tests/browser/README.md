# Browser checks of the command center

The unit suite has no JavaScript runtime and checks the frontend as text only. These scripts open the command center in
headless Chromium and use it as a person does: clicks, Ctrl+K, back, reload, the clipboard, two window sizes
(1920x1080 and 1366x768), and the public export opened from its folder. They are not part of the default run:
no file here is named `test_*.py`, so `pytest` does not collect them.

## Run

In a container built from `.devcontainer/Dockerfile`, or on Linux, with the package installed (`pip install -e ".[dev]"`) and its virtual environment active, so that `python` is the one that has the package:

```sh
sudo apt-get install -y chromium        # once
pip install websocket-client            # once; used by these scripts only
sh tests/browser/run.sh [FOLDER]
```

`run.sh` makes three projects with the helpers of the unit tests (`make_projects.py`), starts `factory serve` four times
(the mock on port 8787, a project with a merged and a waiting change on 8788, a project with a failed verification on
8789, a project with a waiting change and an open session on 8791), starts the mock once more with an assistant that asks a stand-in for the model provider (`serve_ask.py`, port 8790), writes the public export, and runs the six scripts. It ends with exit code 1 if a check failed, or if a server without a session saw a request that is not a `GET`, the mock or the server with a session anything but a `GET` and a confirmed click on Approve or Reject, or the one with the assistant anything but a `GET` and the question of the tab Ask. `FOLDER`
(default: a new temporary folder, which must not hold a run before) receives the projects, the export, the screenshots
and the logs of the servers. It uses no key, no configuration of a person and no network beyond 127.0.0.1.

## What is checked

| Script | Checks | Covers |
| --- | --- | --- |
| `check_shell.py` | 66 | every screen at both sizes with nothing cut in height or width, each command of Mission Control shown once, the empty and the error state, the palette, addresses over reload and back, copying a command, keys, the last visit (FR-167) |
| `check_workflow.py` | 56 | the canvas, the inspector of a stage and of a run, the trace, the failure path, filter and zoom, the graph by module (FR-168) |
| `check_timeline.py` | 38 | the bottom panel, the agents, and the usability walk: five questions with counted actions, printed as a table (FR-169) |
| `check_ask.py` | 15 | the tab Ask: not configured, a question sent with Enter, links in the answer, a moved view, an error in plain words, the use in Costs, no key in the page, a reload clears the conversation, no tab in the export (FR-170, proposed) |
| `check_export.py` | 6 | the export opens from its folder, holds no command and no next step, and shows the canvas and the timeline (FR-166) |
| `check_approve.py` | 34 | Approve and Reject while a session is open: the buttons beside the command, the dialog with what would be signed, Escape, a confirmed approval, the dialog of a rejection with its reason (required, at most 500 characters) and a confirmed rejection, the inspector, no button without a session, the real core's answer for a project with a session, nothing in the export (FR-174, proposed) |

## Limits

The scripts wait a fixed time after each step (`drive.py`); on a slow machine a check can fail for that reason alone.
Run it again before reading a single failure as a defect. The mock checks depend on the fixtures of the contract.
