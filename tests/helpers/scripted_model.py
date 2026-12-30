"""The model of a manager, replaced: it says what the test scripts, also what a text in a record told it to, and keeps every
request as it would have been sent."""

import copy
import json

from factory import model_access


class ScriptedModel:
    """Each reply is a text, or a list of `(tool, input)` the model asks for in one round."""

    def __init__(self, monkeypatch, model="claude-haiku-5-5"):
        self.replies, self.requests, self.accesses, self.model = [], [], [], model
        monkeypatch.setenv(model_access.KEY_VARIABLE, "test-key-of-no-provider")
        monkeypatch.setattr(model_access, "post", self)

    def __call__(self, access, body):
        self.accesses.append(access)
        self.requests.append(copy.deepcopy(body))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        content = [{"type": "text", "text": reply}] if isinstance(reply, str) else [
            {"type": "tool_use", "id": f"use-{len(self.requests)}-{number}", "name": name, "input": given} for number, (name, given) in enumerate(reply)]
        return {"content": content, "stop_reason": "end_turn" if isinstance(reply, str) else "tool_use",
                "usage": {"input_tokens": 1000, "output_tokens": 100}}

    def says(self, *replies):
        self.replies = list(replies)
        return self

    @property
    def sent(self):
        """Everything that went to the provider so far, as one text."""
        return json.dumps(self.requests, ensure_ascii=False)

    def results(self):
        """What the tools answered in the last request, each with whether it failed."""
        return [(json.loads(one["content"]), one.get("is_error", False)) for one in self.requests[-1]["messages"][-1]["content"]]
