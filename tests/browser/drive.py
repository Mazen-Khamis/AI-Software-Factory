"""Drives headless Chromium through the DevTools protocol, and counts the checks of one script. See README.md."""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

import websocket

PORT = 9333
OUT = os.environ.get("BROWSER_CHECKS", "/tmp/browser-checks")       # run.sh sets it: projects, export, profiles, screenshots
MOCK, LIVE, BLOCKED = (f"http://127.0.0.1:{port}/?theme=dark&live=off" for port in (8787, 8788, 8789))
results = []
KEYS = {"k": ("k", "KeyK", 75), "Enter": ("Enter", "Enter", 13), "ArrowDown": ("ArrowDown", "ArrowDown", 40),
        "Escape": ("Escape", "Escape", 27), "?": ("?", "Slash", 191), "[": ("[", "BracketLeft", 219), "b": ("b", "KeyB", 66),
        **{str(n): (str(n), f"Digit{n}", 48 + n) for n in range(1, 9)}}


class Browser:
    def __init__(self, width=1366, height=768, profile=f"{OUT}/chrome"):
        self.process = subprocess.Popen(
            ["chromium", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--remote-debugging-port={PORT}",
             "--remote-allow-origins=*", f"--user-data-dir={profile}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                break
            except OSError:
                time.sleep(0.25)
        page = next(entry for entry in pages if entry["type"] == "page")
        self.socket, self.number = websocket.create_connection(page["webSocketDebuggerUrl"]), 0
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
        self.call("Browser.grantPermissions", permissions=["clipboardReadWrite", "clipboardSanitizedWrite"])

    def call(self, method, **params):
        self.number += 1
        self.socket.send(json.dumps({"id": self.number, "method": method, "params": params}))
        while True:
            answer = json.loads(self.socket.recv())
            if answer.get("id") == self.number:
                assert "error" not in answer, answer
                return answer["result"]

    def goto(self, url, wait=1.2):
        self.call("Page.navigate", url=url)
        time.sleep(wait)

    def js(self, expression, wait=0.0):
        value = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)["result"].get("value")
        time.sleep(wait)
        return value

    def key(self, name, ctrl=False, wait=0.4):
        key, code, number = KEYS[name]
        for kind in ("keyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", type=kind, key=key, code=code, windowsVirtualKeyCode=number, modifiers=2 if ctrl else 0,
                      **({"text": key} if kind == "keyDown" and len(key) == 1 and not ctrl else {}))
        time.sleep(wait)

    def type(self, text, wait=0.3):
        self.call("Input.insertText", text=text)
        time.sleep(wait)

    def click(self, selector, wait=0.8):
        """Click the first element the selector names, in the middle, as a mouse does. Returns False if there is none."""
        box = self.js(f"(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return null; e.scrollIntoView({{block: 'center'}});"
                      "const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        if not box:
            return False
        for kind in ("mousePressed", "mouseReleased"):
            self.call("Input.dispatchMouseEvent", type=kind, x=box[0], y=box[1], button="left", clickCount=1)
        time.sleep(wait)
        return True

    def text(self, selector="body"):
        return self.js(f"(() => {{ const e = document.querySelector({json.dumps(selector)}); return e ? e.innerText ?? e.textContent : null; }})()")

    def hash(self):
        return self.js("location.hash")

    def shot(self, path):
        with open(path, "wb") as out:
            out.write(base64.b64decode(self.call("Page.captureScreenshot", format="png")["data"]))

    def close(self):
        self.socket.close()
        self.process.terminate()
        self.process.wait(timeout=10)


def check(name, ok, detail=""):
    """Count one check and print it; the detail is printed only when it fails."""
    results.append(bool(ok))
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def fits(browser, name):
    """Check that the page fits the window and that no panel and no drawing is cut, in height or in width."""
    wide = browser.js("document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight")
    panels = browser.js("[...document.querySelectorAll('main .panel')].every((p) => p.scrollHeight <= p.clientHeight + 1"
                        " && p.scrollWidth <= p.clientWidth + 1)")
    canvas = browser.js("[...document.querySelectorAll('svg.workflow, svg.code-graph')].every((s) => s.getBoundingClientRect().width <= "
                        "s.closest('.panel').clientWidth)")
    check(f"{name}: nothing is clipped", wide and panels and canvas, f"{wide} {panels} {canvas}")


def finish():
    """Print the count and end with exit code 1 if a check failed."""
    print(f"{sum(results)} of {len(results)} checks ok")
    sys.exit(0 if all(results) else 1)
