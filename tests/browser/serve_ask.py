"""A command center on the fixtures whose assistant asks a stand-in for the model provider; for check_ask.py.

Usage: python tests/browser/serve_ask.py PORT. No key of a person and no network: the key is a dummy, the stand-in
answers on 127.0.0.1, and what it answers depends only on the words of the question.
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from factory.center import assistant
from factory.center.adapters import MockAdapter
from factory.center.server import HOST, make_server

KEY = "factory-browser-check-key-not-a-real-key"
USE = {"input_tokens": 1200, "output_tokens": 80}


def reply(body: dict) -> tuple[int, dict]:
    """The answer of the stand-in: a view for "open", a failure for "fail", a text after a tool result and otherwise."""
    last = body["messages"][-1]["content"]
    if not isinstance(last, str):
        return 200, {"content": [{"type": "text", "text": "I opened TASK-0001. It belongs to REQ-0001."}], "stop_reason": "end_turn", "usage": USE}
    if "fail" in last.lower():
        return 529, {"type": "error", "error": {"type": "overloaded_error", "message": "overloaded"}}
    if "open" in last.lower():
        tool = {"type": "tool_use", "id": "toolu_1", "name": "navigate", "input": {"route": "#/workflows/tasks/TASK-0001"}}
        return 200, {"content": [tool], "stop_reason": "tool_use", "usage": USE}
    return 200, {"content": [{"type": "text", "text": "One change waits for you: TASK-0001 of REQ-0001."}], "stop_reason": "end_turn", "usage": USE}


class Provider(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        status, answer = reply(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        data = json.dumps(answer).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    provider = ThreadingHTTPServer((HOST, 0), Provider)
    threading.Thread(target=provider.serve_forever, daemon=True).start()
    log = Path(os.environ.get("BROWSER_CHECKS", "/tmp/browser-checks")) / "ask-state" / assistant.USE_LOG
    access = assistant.Access(KEY, url=f"http://{HOST}:{provider.server_address[1]}/v1/messages", log=log)
    make_server(MockAdapter(), int(sys.argv[1]), access=access).serve_forever()
