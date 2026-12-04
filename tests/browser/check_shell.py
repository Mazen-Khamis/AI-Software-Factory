"""The shell in a real browser: palette, addresses, back, reload, last visit, every screen at two sizes (FR-167)."""
from drive import LIVE, MOCK, OUT, Browser, check, finish, fits

for width, height in ((1920, 1080), (1366, 768)):
    browser = Browser(width, height, profile=f"{OUT}/chrome-{width}")
    size = f"{width}x{height}"
    browser.goto(MOCK + "#/")
    check(f"{size} mission control shows what needs the human", "Needs you" in browser.text("main") and "factory decide" in browser.text("main"))
    fits(browser, f"{size} mission")
    commands = browser.js("[...document.querySelectorAll('main .panel')[0].querySelectorAll('code')].map((c) => c.textContent)")
    check(f"{size} each command of what needs the human is shown once", commands and len(commands) == len(set(commands)), str(commands))
    check(f"{size} the last header of the table of sums is readable in full",
          browser.js("(() => { const h = [...document.querySelectorAll('main th')].find((x) => x.textContent === 'Runs without estimate');"
                     " const p = h.closest('.panel').getBoundingClientRect(), r = h.getBoundingClientRect(); return r.right <= p.right && r.left >= p.left; })()"))
    browser.shot(f"{OUT}/ws1-mock-mission-{size}.png")
    for name, path in (("decisions", "#/decisions"), ("activity", "#/activity"), ("evidence", "#/evidence"), ("costs", "#/costs"),
                       ("projects", "#/projects"), ("project", "#/projects/trusscalc"), ("workflows", "#/workflows"), ("agents", "#/agents")):
        browser.goto(MOCK + path, wait=1.0)
        check(f"{size} {name} draws", browser.js("document.querySelectorAll('main .panel').length") > 0)
        fits(browser, f"{size} {name}")
    browser.goto(MOCK + "#/?case=empty")
    check(f"{size} empty overview says why", "No project to show" in browser.text("main"))
    browser.shot(f"{OUT}/ws1-mock-mission-empty-{size}.png")
    browser.goto(MOCK + "#/?case=error")
    check(f"{size} error overview says what failed", "Could not show this" in browser.text("main"))
    browser.shot(f"{OUT}/ws1-mock-mission-error-{size}.png")

    # the palette: Ctrl+K, type, Enter jumps; the address is stable over reload and back
    browser.goto(MOCK + "#/")
    browser.key("k", ctrl=True)
    check(f"{size} Ctrl+K opens the palette", browser.js("document.getElementById('palette').open") is True)
    browser.type("a81c27 run")
    browser.shot(f"{OUT}/ws1-mock-palette-{size}.png")
    listed = browser.text("#palette ul")
    browser.key("Enter")
    target = browser.hash()
    check(f"{size} the palette jumps to a run", "RUN-20261202T140733Z-a81c27" in target and "RUN-20261202T140733Z-a81c27" in listed, target)
    check(f"{size} the inspector follows the selection", "RUN-20261202T140733Z-a81c27" in browser.text("#inspector")
          and "Trace of records" in browser.text("#inspector"))
    browser.shot(f"{OUT}/ws1-mock-selected-run-{size}.png")
    browser.js("location.reload()", wait=1.5)
    check(f"{size} reload keeps the selection", browser.hash() == target and "RUN-20261202T140733Z-a81c27" in browser.text("#inspector"))
    browser.js("history.back()", wait=1.0)
    check(f"{size} back returns to mission control", browser.hash() in ("#/", "") and "Needs you" in browser.text("main"), browser.hash())
    browser.key("k", ctrl=True)
    browser.type("copy approve change")
    browser.key("Enter")
    copied = browser.js("navigator.clipboard.readText()")
    check(f"{size} the palette copies a command", (copied or "").startswith("factory approve change RUN-"), str(copied))
    browser.key("4")
    check(f"{size} key 4 opens decisions", browser.hash() == "#/decisions", browser.hash())
    browser.key("[")
    check(f"{size} [ collapses the navigation", browser.js("document.body.dataset.nav") == "closed")
    browser.shot(f"{OUT}/ws1-mock-decisions-nav-closed-{size}.png")
    browser.key("[")

    # the last visit: the second visit of this browser lists what was added since the first
    browser.goto(LIVE + "#/")
    first = browser.text("main")
    browser.js("sessionStorage.clear(); localStorage.setItem('factory.center.lastVisit', '2026-12-04T09:06:00.000Z'); location.reload()", wait=1.5)
    second = browser.text("main")
    check(f"{size} live: since the last visit lists the records added after it",
          "records were added since 2026-12-04 09:06" in second and "verification passed" in second, second[-400:])
    check(f"{size} live: an idle factory shows the latest merged change", "The factory is idle" in first and "Latest completed work" in first)
    fits(browser, f"{size} live mission")
    browser.shot(f"{OUT}/ws1-live-mission-{size}.png")
    browser.close()

finish()
