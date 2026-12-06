"""Approve and Reject in a real browser while a session is open (FR-174, proposed with the second step of RC-005).

The mock answers its fixtures: the buttons, the dialog with what would be signed, a confirmed approval, a rejection with
its reason. A project without a session shows the command as text, as before. A project with an open session hands the
click to the real core, which answers here with an error: the checks run without GitHub and outside a released
checkout. The public export holds no control and no token.
"""
from drive import LIVE, MOCK, OUT, Browser, check, finish

SESSION = "http://127.0.0.1:8791/?theme=dark&live=off"
DIALOG = "dialog.decide"
RUN, HEAD, EVIDENCE = "RUN-20261202T140733Z-a81c27", "e8a9f90c6b1d24f7a35e0c9d8b7a6f5e4d3c2b1a", "EV-20261202T143958Z-b3a7c4"


def dialog_open(browser):
    return browser.js(f"document.querySelector({DIALOG!r})?.open === true")


def confirm(browser, decision):
    browser.click(f"{DIALOG} .decide-{decision}", wait=1.5)
    return browser.text(DIALOG) or ""


def confirm_disabled(browser):
    return browser.js(f"document.querySelector('{DIALOG} .decide-reject').disabled")


def type_reason(browser, reason):
    browser.click(f"{DIALOG} textarea")
    browser.type(reason)


browser = Browser(1366, 768, profile=f"{OUT}/chrome-approve")

# the mock: a session is open, the one change that waits gets the two buttons beside its command
browser.goto(MOCK + "#/decisions", wait=3)
buttons = browser.js("[...document.querySelectorAll('main .decide-approve, main .decide-reject')].map((b) => b.textContent).join()")
check("the change that waits has Approve and Reject; the blocker and the states have none", buttons == "Approve,Reject", buttons)
check("the command stays beside the buttons (IR-021)",
      f"factory approve change {RUN}" in browser.js("document.querySelector('main .decide-approve').closest('.decide-control').textContent"))
check("the bar says that a session is open", browser.text("#mode") == "session open")
check("the buttons have names for a screen reader", browser.js("document.querySelector('main .decide-approve').getAttribute('aria-label')") == "Approve the change of TASK-0002")
browser.click("main .decide-approve")
text = browser.text(DIALOG) or ""
check("a click opens the dialog and nothing is sent yet", dialog_open(browser) and "Approve the change of TASK-0002?" in text, text[:200])
for name, value in (("the run", RUN), ("the head commit", HEAD), ("the evidence", EVIDENCE), ("the session", "SES-20261206T080000Z-5e5510"),
                    ("the policy", "sha256:9c9294a5d4b5…"), ("the clause of the policy", "all tasks, at most 4 h and 10 decisions"),
                    ("the equivalent command", f"factory approve change {RUN}"), ("what the core does", "signs with the session key")):
    check(f"the dialog shows {name}", value in text, text[:600])
check("the focus is on Cancel, so Enter approves nothing", browser.js(f"document.activeElement.textContent") == "Cancel")
browser.shot(f"{OUT}/approve-dialog-dark-1366x768.png")
browser.key("Escape")
check("Escape closes the dialog", not dialog_open(browser))
browser.click("main .decide-approve")
result = confirm(browser, "approve")
check("a confirmed approval shows the record the core wrote", "Approved: approval APR-20261206T093000Z-7c1d2e written" in result, result[-400:])
check("and the next command", f"factory merge {RUN}" in result and browser.js(f"document.querySelector('{DIALOG} .result').getAttribute('role')") == "status")
browser.shot(f"{OUT}/approve-done-dark-1366x768.png")
browser.click(f"{DIALOG} .actions button")
check("Close closes the dialog", not dialog_open(browser))
browser.click("main .decide-reject")
text = browser.text(DIALOG) or ""
check("Reject opens the dialog, asks for the reason and sends nothing yet", dialog_open(browser) and "Reject the change of TASK-0002?" in text
      and "Reason (required, at most 500 characters)" in text, text[:300])
check("the dialog shows what would be signed and the equivalent command of a rejection",
      all(word in text for word in (RUN, HEAD, "SES-20261206T080000Z-5e5510", f'factory reject {RUN} --reason "<why>"')), text[:600])
check("the button that confirms a rejection is disabled until a reason is typed", confirm_disabled(browser) is True)
check("the field of the reason takes at most 500 characters", browser.js(f"document.querySelector('{DIALOG} textarea').maxLength") == 500)
type_reason(browser, "Not this way: the forces are summed, not per member.")
check("a typed reason enables it", confirm_disabled(browser) is False)
browser.shot(f"{OUT}/reject-dialog-dark-1366x768.png")
result = confirm(browser, "reject")
check("a confirmed rejection shows the record the core wrote and that the pull request is closed",
      "Rejected: rejection REJ-20261206T094500Z-3b9e1f written" in result and "the pull request is closed" in result, result[-400:])
check("and is announced as a status, not an alert", browser.js(f"document.querySelector('{DIALOG} .result').getAttribute('role')") == "status")
browser.shot(f"{OUT}/reject-done-dark-1366x768.png")
browser.click(f"{DIALOG} .actions button")
browser.js(f"location.hash = '#/decisions/runs/{RUN}'", wait=1.5)
check("the inspector offers the same two buttons for the selected change",
      browser.js("document.querySelectorAll('#inspector .decide-approve, #inspector .decide-reject').length") == 2)

# the light theme
browser.goto(MOCK.replace("dark", "light") + "#/decisions", wait=3)
browser.click("main .decide-approve")
browser.shot(f"{OUT}/approve-dialog-light-1366x768.png")
confirm(browser, "approve")
browser.shot(f"{OUT}/approve-done-light-1366x768.png")
browser.click(f"{DIALOG} .actions button")
browser.click("main .decide-reject")
type_reason(browser, "Not this way: the forces are summed, not per member.")
browser.shot(f"{OUT}/reject-dialog-light-1366x768.png")
confirm(browser, "reject")
browser.shot(f"{OUT}/reject-done-light-1366x768.png")

# a project without a session: the command as text, as before
browser.goto(LIVE + "#/decisions", wait=3)
check("without a session there is no button", browser.js("document.querySelectorAll('.decide-approve, .decide-reject').length") == 0)
check("and the bar says read-only", browser.text("#mode") == "read-only")
check("and the command is shown as text", "factory approve change RUN-" in (browser.text("main") or ""))
browser.shot(f"{OUT}/approve-no-session-dark-1366x768.png")

# a project with an open session: the real core answers the click; here without GitHub and outside a released checkout
browser.goto(SESSION + "#/decisions", wait=3)
check("with a session the real project shows the buttons", browser.js("document.querySelectorAll('main .decide-approve').length") == 1)
browser.click("main .decide-approve")
text = browser.text(DIALOG) or ""
check("the dialog shows the real run, head commit, evidence and session",
      all(word in text for word in ("RUN-", "EV-", "SES-", "TASK-0001", "sha256:")) and bool(browser.js(f"/[0-9a-f]{{40}}/.test(document.querySelector({DIALOG!r}).textContent)")), text[:500])
result = confirm(browser, "approve")
check("the core answers, and the answer is shown with its word and its text",
      browser.js(f"document.querySelector('{DIALOG} .result.refused') !== null") and ("Refused" in result or "did not answer" in result or "environment" in result or "checkout" in result), result[-500:])
page = browser.js("document.documentElement.outerHTML")
check("nothing of a key is in the page", "PRIVATE KEY" not in page and "/session/key" not in page and "FACTORY_HUMAN_KEY" not in page)
browser.shot(f"{OUT}/approve-core-error-dark-1366x768.png")

# the public export
browser.goto(f"file://{OUT}/public/index.html#/decisions", wait=3)
check("the public export has no button, no dialog and no token",
      browser.js("document.querySelectorAll('.decide-approve, .decide-reject, dialog.decide, meta[name=factory-token]').length") == 0)
browser.close()
finish()
