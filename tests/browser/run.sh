#!/bin/sh
# The browser checks of the command center. Usage: tests/browser/run.sh [FOLDER]; see README.md.
# Ends with exit code 1 if a check failed. The folder holds the projects, the export, the screenshots and the logs.
cd "$(dirname "$0")/../.." || exit 1
BROWSER_CHECKS="${1:-$(mktemp -d)}"
export BROWSER_CHECKS FACTORY_PROJECT= FACTORY_HUMAN_KEY= FACTORY_ASSISTANT_API_KEY= XDG_STATE_HOME="$BROWSER_CHECKS/state"
mkdir -p "$BROWSER_CHECKS"
python -m pytest -q -p no:cacheprovider tests/browser/make_projects.py || exit 1
python -m factory.cli serve --mock --port 8787 >"$BROWSER_CHECKS/serve-mock.log" 2>&1 &
servers="$servers $!"
python -m factory.cli serve --project "$BROWSER_CHECKS/live" --port 8788 >"$BROWSER_CHECKS/serve-live.log" 2>&1 &
servers="$servers $!"
python -m factory.cli serve --project "$BROWSER_CHECKS/blocked" --port 8789 >"$BROWSER_CHECKS/serve-blocked.log" 2>&1 &
servers="$servers $!"
python tests/browser/serve_ask.py 8790 >"$BROWSER_CHECKS/ask-server.log" 2>&1 &     # the mock with an assistant that asks a stand-in
servers="$servers $!"
python -m factory.cli serve --project "$BROWSER_CHECKS/session" --port 8791 >"$BROWSER_CHECKS/serve-session.log" 2>&1 &   # a session is open
servers="$servers $!"
trap 'kill $servers 2>/dev/null' EXIT
python -m factory.cli export --project "$BROWSER_CHECKS/live" --public "$BROWSER_CHECKS/public" || exit 1
sleep 3
failed=0
for script in check_shell check_workflow check_timeline check_export check_ask check_approve; do
  echo "== $script"
  python "tests/browser/$script.py" || failed=1
done
# The frontend only reads: every request the two servers without a session saw while the checks ran is a GET.
if grep -h 'HTTP/1' "$BROWSER_CHECKS"/serve-live.log "$BROWSER_CHECKS"/serve-blocked.log | grep -qv '"GET '; then
  echo "FAIL a request other than GET reached a server without a session"
  failed=1
else
  echo "ok   the servers without a session saw only GET requests ($(grep -h 'HTTP/1' "$BROWSER_CHECKS"/serve-live.log "$BROWSER_CHECKS"/serve-blocked.log | wc -l))"
fi
# The mock and the server with a session saw, besides GET, only confirmed clicks on Approve or Reject (FR-174, proposed).
if grep -h 'HTTP/1' "$BROWSER_CHECKS"/serve-mock.log "$BROWSER_CHECKS"/serve-session.log | grep -v '"GET ' | grep -qv '"POST /v0/changes/'; then
  echo "FAIL the mock or the server with a session saw a request that is neither a GET nor a decision"
  failed=1
else
  echo "ok   the mock and the server with a session saw only GET requests and $(grep -h '"POST /v0/changes/' "$BROWSER_CHECKS"/serve-mock.log "$BROWSER_CHECKS"/serve-session.log | wc -l) decisions"
fi
# The one request with a body is the question of the tab Ask, and only the server with an assistant saw it.
if grep 'HTTP/1' "$BROWSER_CHECKS/ask-server.log" | grep -v '"GET ' | grep -qv '"POST /v0/ask '; then
  echo "FAIL the server with the assistant saw a request that is neither a GET nor a question"
  failed=1
else
  echo "ok   the server with the assistant saw only GET requests and $(grep -c '"POST /v0/ask ' "$BROWSER_CHECKS/ask-server.log") questions"
fi
echo "screenshots and logs: $BROWSER_CHECKS"
exit $failed
