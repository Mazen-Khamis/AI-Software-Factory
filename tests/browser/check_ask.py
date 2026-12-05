"""The tab Ask of the inspector in a real browser: a question, an answer with links, a moved view, the errors (FR-170, proposed)."""
from drive import MOCK, OUT, Browser, check, finish
from serve_ask import KEY

ASK = "http://127.0.0.1:8790/?live=off"
TAB = "#inspector .tabs button:nth-of-type(2)"


def ask(browser, question):
    browser.click(".ask-input input", wait=0.2)
    browser.type(question)
    browser.key("Enter", wait=1.5)
    return browser.text(".ask-log") or ""


browser = Browser(1366, 768, profile=f"{OUT}/chrome-ask")

# without a key: the tab says so and takes no question
browser.goto(MOCK, wait=3)
check("the inspector has the tabs Details and Ask", browser.js("document.querySelectorAll('#inspector .tabs button').length") == 2)
browser.click(TAB)
side = browser.text("#inspector") or ""
check("without a key the tab says not configured, with the hint", "Not configured." in side and "FACTORY_ASSISTANT_API_KEY" in side, side[:300])
check("and takes no question", browser.js("document.querySelector('.ask-input input').disabled && document.querySelector('.ask-input button').disabled"))
browser.shot(f"{OUT}/ask-not-configured-dark-1366x768.png")

# with a key: a question, sent with Enter
browser.goto(ASK + "&theme=dark", wait=3)
browser.click(TAB)
log = ask(browser, "What waits for me?")
check("a question is answered below it", "You: What waits for me?" in log and "Assistant: One change waits for you" in log, log[:300])
check("the use of the answer is shown as estimated", "Use, estimated: 1200 input and 80 output tokens" in log, log[:400])
check("identifiers in the answer are links", browser.js("[...document.querySelectorAll('.ask-log a')].map((a) => a.getAttribute('href')).join(' ')")
      == "#/projects/trusscalc/workflows/tasks/TASK-0001 #/projects/trusscalc/chains/REQ-0001")
check("the field is empty and has the focus again", browser.js("document.activeElement === document.querySelector('.ask-input input') && document.activeElement.value === ''"))
browser.shot(f"{OUT}/ask-answer-dark-1366x768.png")

log = ask(browser, "Open the first task")
check("an accepted view moves the command center and says so", browser.hash() == "#/workflows/tasks/TASK-0001" and "Moved: the view is now #/workflows/tasks/TASK-0001" in log, f"{browser.hash()} {log[-300:]}")
check("the tab Ask stays open with the whole conversation", "What waits for me?" in log and browser.js(f"document.querySelector({TAB!r}).getAttribute('aria-selected')") == "true")
log = ask(browser, "Now fail")
check("a provider that does not answer is said in plain words", "The model provider cannot be reached." in log, log[-300:])
check("an error is announced", browser.js("document.querySelectorAll('.ask-log [role=alert]').length") == 1)
browser.shot(f"{OUT}/ask-moved-and-error-dark-1366x768.png")
check("the key is nowhere in the page", KEY not in browser.js("document.documentElement.outerHTML"))

browser.js("location.hash = '#/costs'", wait=1.5)
costs = browser.text("main") or ""
check("the costs show the assistant apart, as estimated", "Assistant, estimated" in costs and "claude-haiku-5-5" in costs and "3600" in costs, costs[-400:])
browser.shot(f"{OUT}/ask-costs-dark-1366x768.png")

# a reload clears the conversation; the light theme
browser.goto(ASK + "&theme=light", wait=3)
browser.click(TAB)
check("a reload clears the conversation", (browser.text(".ask-log") or "").strip() == "")
ask(browser, "What waits for me?")
ask(browser, "Now fail")
browser.shot(f"{OUT}/ask-answer-and-error-light-1366x768.png")

# the public export
browser.goto(f"file://{OUT}/public/index.html", wait=3)
check("the public export has no tab Ask", browser.js("[...document.querySelectorAll('#inspector .tabs button')].map((b) => b.textContent).join()") == "Details")
browser.close()
finish()
