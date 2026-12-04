"""The workflow in a real browser: canvas, inspector, cross-linking, the graph by module (FR-168)."""
from drive import LIVE, MOCK, OUT, Browser, check, finish, fits

STAGE = "a.stage[href*='TASK-0002'][href*='change_approval']"

for width, height in ((1920, 1080), (1366, 768)):
    browser = Browser(width, height, profile=f"{OUT}/chrome2-{width}")
    size = f"{width}x{height}"
    browser.goto(MOCK + "#/projects/trusscalc/workflows")
    check(f"{size} the canvas draws 3 tasks with 7 stages each", browser.js("document.querySelectorAll('svg.workflow a.stage').length") == 21)
    smallest = browser.js("parseFloat(getComputedStyle(document.querySelector('svg.workflow .state')).fontSize) * document.querySelector('svg.workflow').getBoundingClientRect().width / document.querySelector('svg.workflow').viewBox.baseVal.width")
    check(f"{size} the smallest text of the canvas is drawn at 9 px or more", smallest >= 9, str(smallest))
    fits(browser, f"{size} workflows")
    browser.shot(f"{OUT}/ws2-mock-workflows-{size}.png")

    check(f"{size} a stage can be clicked", browser.click(STAGE))
    target = browser.hash()
    side = browser.text("#inspector")
    check(f"{size} the address names the stage", target == "#/projects/trusscalc/workflows/tasks/TASK-0002/stages/change_approval", target)
    check(f"{size} the inspector shows the stage, its record, the command and the key",
          all(part in side for part in ("Stage: Change approval", "waiting", "EV…b3a7c4", "factory approve change RUN-20261202T140733Z-a81c27",
                                        "Key it needs", "human")), side[:600])
    check(f"{size} the stage is highlighted on the canvas", browser.js("document.querySelectorAll('svg.workflow a.stage.selected').length") == 1)
    browser.shot(f"{OUT}/ws2-mock-stage-selected-{size}.png")
    browser.js("location.reload()", wait=1.5)
    check(f"{size} reload keeps the stage", browser.hash() == target and "Stage: Change approval" in browser.text("#inspector"))

    # a run and one entry of its trace: the entry lights the stage it belongs to
    browser.goto(MOCK + "#/projects/trusscalc/tasks/TASK-0001/runs/RUN-20261201T091502Z-3f9a0c")
    side = browser.text("#inspector")
    check(f"{size} the short address of a run opens the workflows with the run in the inspector",
          all(part in side for part in ("RUN-20261201T091502Z-3f9a0c", "claude-code 2.1.330", "claude-sonnet-5-5", "23 min 38 s", "0.4100",
                                        "Trace of records")), side[:900])
    check(f"{size} the run lights the stages of its trace", browser.js("document.querySelectorAll('svg.workflow a.stage.selected').length") == 3)
    check(f"{size} a trace entry can be clicked", browser.click("#inspector .trace a[href*='EV-20261201T094120Z-6e2f18']"))
    lit = browser.js("[...document.querySelectorAll('svg.workflow a.stage.selected')].map((a) => a.getAttribute('href').split('/stages/')[1])")
    check(f"{size} the trace entry lights its stage only", lit == ["verification"], str(lit))
    check(f"{size} and the record is marked in the bottom panel or its trace",
          browser.js("document.querySelectorAll('#inspector .trace li.selected').length") == 1)
    browser.shot(f"{OUT}/ws2-mock-run-trace-{size}.png")

    # states that are not success: the failure path, the filter, zoom
    browser.goto(MOCK + "#/projects/trusscalc/workflows?case=warning")
    words = browser.text("svg.workflow")
    check(f"{size} blocked, failed, active and waiting stages are words on the canvas",
          all(word in words for word in ("✕ failed", "▲ active", "○ waiting", "● completed", "■ open: verification_", "■ open: turn_limit")))
    fits(browser, f"{size} workflows warning")
    browser.shot(f"{OUT}/ws2-mock-workflows-warning-{size}.png")
    browser.click("a.stage[href*='TASK-0005'][href*='verification']")
    side = browser.text("#inspector")
    check(f"{size} a failed verification shows its context", all(part in side for part in ("Stage: Verification", "failed", "Failures",
          "verification_failed (open)", "2 of 14 acceptance tests failed", "factory decide BLK-20261203T113005Z-5d5d5d")), side[:700])
    check(f"{size} and does not turn the other tasks red",
          browser.js("document.querySelectorAll('svg.workflow a.stage.is-failed').length") == 2
          and browser.js("document.querySelectorAll('svg.workflow a.stage.ok').length") >= 15)
    browser.shot(f"{OUT}/ws2-mock-failed-verification-{size}.png")
    browser.js("(() => { const s = document.querySelector('main select'); s.value = 'failed'; s.dispatchEvent(new Event('change')); })()", wait=0.5)
    check(f"{size} the filter by state leaves the tasks with a failed stage", browser.js("document.querySelectorAll('svg.workflow a.task').length") == 2)
    browser.click("main .tools button[aria-label='Zoom in']")
    zoomed = browser.js("document.querySelector('svg.workflow g').getAttribute('transform')")
    browser.click("main .tools button[aria-label='Fit the drawing to the panel']")
    fitted = browser.js("document.querySelector('svg.workflow g').getAttribute('transform')")
    check(f"{size} zoom and fit move the canvas", "scale(1.25)" in zoomed and "scale(1)" in fitted, f"{zoomed} {fitted}")
    browser.js("(() => { const s = document.querySelector('main select'); s.value = ''; s.dispatchEvent(new Event('change')); })()")

    browser.goto(MOCK + "#/projects/beamcheck/workflows")
    check(f"{size} an empty workflow says what would appear", "No task yet" in browser.text("main"))
    browser.shot(f"{OUT}/ws2-mock-workflows-empty-{size}.png")
    browser.goto(MOCK + "#/projects/trusscalc/workflows?case=error")
    check(f"{size} an error says what failed", "Could not show this" in browser.text("main"))

    # the graph of the code as a tab of the project, by module
    browser.goto(MOCK + "#/projects/trusscalc")
    check(f"{size} the project has the tabs summary and code graph", browser.click("nav.tabs a[href$='/graph']") and browser.hash() == "#/projects/trusscalc/graph")
    modules = browser.js("document.querySelectorAll('svg.code-graph g.module').length")
    check(f"{size} the graph is drawn by module", modules and modules > 0, str(modules))
    browser.click("svg.code-graph g.module")
    check(f"{size} a module opens on click and shows its nodes", browser.js("document.querySelectorAll('svg.code-graph g.module.open circle.node').length") > 0)
    fits(browser, f"{size} graph")
    browser.shot(f"{OUT}/ws2-mock-graph-modules-{size}.png")

    # live
    browser.goto(LIVE + "#/workflows")
    words = browser.text("svg.workflow")
    check(f"{size} live: two tasks, one merged and one that waits for the approval of its change",
          browser.js("document.querySelectorAll('svg.workflow a.stage').length") == 14 and "needs you" in words and words.count("● completed") >= 12, words[-300:])
    browser.click("a.stage[href*='TASK-0002'][href*='change_approval']")
    side = browser.text("#inspector")
    check(f"{size} live: the stage shows the command of the core and the key", "factory approve change RUN-" in side and "human" in side, side[:500])
    fits(browser, f"{size} live workflows")
    browser.shot(f"{OUT}/ws2-live-workflows-{size}.png")
    browser.close()

finish()
