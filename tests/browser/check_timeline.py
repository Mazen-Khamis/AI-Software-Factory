"""The bottom panel, the agents and the usability walk with counted actions, in a real browser (FR-169)."""
from drive import BLOCKED, LIVE, MOCK, OUT, Browser, check, finish, fits

walk = []


def tab(browser, label):
    return browser.js(f"(() => {{ const b = [...document.querySelectorAll('#bottom .tabs button')].find((x) => x.textContent === {label!r}); "
                      "if (!b) return false; b.click(); return true; })()", wait=0.4)


class Walk:
    """One task of the usability check: actions are counted, screens are the distinct screens seen."""

    def __init__(self, browser, mode, base, task):
        self.browser, self.mode, self.task, self.actions = browser, mode, task, 0
        browser.goto(base + "#/")
        self.screens = [self.screen()]

    def screen(self):
        return self.browser.js("document.querySelector('#nav a[aria-current]')?.textContent.slice(2) ?? 'unknown'")

    def click(self, selector):
        assert self.browser.click(selector), (self.task, selector)
        self.actions += 1
        if self.screen() not in self.screens:
            self.screens.append(self.screen())

    def answered(self, where, *parts):
        text = self.browser.text(where) or ""
        ok = all(part in text for part in parts)
        walk.append((self.task, self.mode, self.actions, len(self.screens), "yes" if ok else "NO", " > ".join(self.screens)))
        check(f"usability {self.mode}: {self.task} within three actions ({self.actions})", ok and self.actions <= 3, text[:300])

for width, height in ((1920, 1080), (1366, 768)):
    browser = Browser(width, height, profile=f"{OUT}/chrome3-{width}")
    size = f"{width}x{height}"
    browser.goto(MOCK + "#/", wait=3)                         # the first page of a new browser takes longer
    check(f"{size} the bottom panel draws the timeline as a chart", browser.js("document.querySelectorAll('#bottom svg.timeline-chart a.mark').length") == 9)
    browser.shot(f"{OUT}/ws3-mock-mission-timeline-{size}.png")
    browser.click("#bottom svg.timeline-chart a.mark")
    check(f"{size} a mark of the timeline selects its record", "/records/" in browser.hash() and "Record" in browser.text("#inspector"), browser.hash())
    check(f"{size} the verification history lists the evidence", tab(browser, "Verification history")
          and browser.text("#bottom").count("verification passed") == 2)
    check(f"{size} durations and counts come from the overview", tab(browser, "Durations and counts")
          and all(part in browser.text("#bottom") for part in ("approval 3", "47 min 15 s", "23 min 37 s / 23 min 38 s")))
    browser.shot(f"{OUT}/ws3-mock-bottom-counts-{size}.png")
    check(f"{size} cost and use says estimated, not billed", tab(browser, "Cost and use") and "estimated, not billed" in browser.text("#bottom")
          and "0.8400" in browser.text("#bottom"))
    tab(browser, "Timeline")
    browser.goto(MOCK + "#/?case=empty")
    check(f"{size} without two records the bottom panel says why there is no chart",
          browser.js("document.querySelectorAll('#bottom svg').length") == 0 and "not available" in browser.text("#bottom"), browser.text("#bottom"))

    browser.goto(MOCK + "#/agents")
    text = browser.text("main")
    check(f"{size} agents lists the coding agent and the verification of the records",
          all(part in text for part in ("claude-code 2.1.330", "coding agent", "verification", "2 completed", "47 min 15 s", "No agent yet")), text[:500])
    browser.click("main a[href*='/agents/agents/claude-code']")
    side = browser.text("#inspector")
    check(f"{size} an agent can be inspected", all(part in side for part in ("Agent", "claude-code 2.1.330", "claude-sonnet-5-5", "RUN…3f9a0c")), side[:400])
    fits(browser, f"{size} agents")
    browser.shot(f"{OUT}/ws3-mock-agents-{size}.png")
    browser.click("#inspector a[href*='RUN-20261201T091502Z-3f9a0c']")
    check(f"{size} a run of the agent leads to its workflow", "/workflows/tasks/TASK-0001/runs/RUN-20261201T091502Z-3f9a0c" in browser.hash(), browser.hash())

    browser.goto(LIVE + "#/")
    check(f"{size} live: the timeline is drawn from the real record times", browser.js("document.querySelectorAll('#bottom svg.timeline-chart a.mark').length") >= 8)
    fits(browser, f"{size} live mission with timeline")
    browser.shot(f"{OUT}/ws3-live-mission-{size}.png")
    browser.goto(LIVE + "#/agents")
    check(f"{size} live: the agents are those of the run and evidence records", browser.js("document.querySelectorAll('main tbody tr').length") == 2,
          browser.text("main")[:300])
    browser.goto(BLOCKED + "#/workflows")
    check(f"{size} live: a failed verification is one failed stage with its blocker",
          browser.js("document.querySelectorAll('svg.workflow a.stage.is-failed').length") == 1
          and browser.js("document.querySelectorAll('svg.workflow a.blocker.open').length") == 1)
    browser.shot(f"{OUT}/ws3-live-failed-verification-{size}.png")

    if width == 1366:                                        # the usability walk, at the smaller size
        for mode, base, blocked in (("mock", MOCK, MOCK), ("live", LIVE, BLOCKED)):
            walking = Walk(browser, mode, base, "1 what needs me now")
            walking.answered("main", "Needs you", "factory approve change RUN-")
            walking = Walk(browser, mode, blocked, "2 why is this task blocked")
            walking.click("main .panel a[href*='/records/BLK-']")
            walking.answered("#inspector", "Waits for you: a blocker to decide", "Reason", "factory decide BLK-")
            walking = Walk(browser, mode, base, "3 which evidence proves this run")
            walking.click("#nav a[title='Workflows']")
            walking.click("svg.workflow a.stage[href*='TASK-0001'][href*='verification']")
            walking.answered("#inspector", "Stage: Verification", "completed", "verification passed", "EV…")
            walking = Walk(browser, mode, base, "4 what happened since yesterday")
            walking.click("#nav a[title='Activity']")
            walking.answered("main", "Activity: every record, newest first", "verification passed", "2026-12-0")
            walking = Walk(browser, mode, base, "5 what did the last change cost")
            walking.answered("main", "Latest completed work", "Estimated cost (USD): estimated, not billed")
    browser.close()

print("\n| Task | Mode | Actions | Screens | Answer shown | Path |\n| --- | --- | --- | --- | --- | --- |")
for row in walk:
    print("| " + " | ".join(str(cell) for cell in row) + " |")
finish()
