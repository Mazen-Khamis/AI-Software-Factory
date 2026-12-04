"""The public export of an open project, opened from its folder in a real browser (FR-166)."""
from drive import OUT, Browser, check, finish

browser = Browser(1366, 768, profile=f"{OUT}/chrome-export")
browser.goto(f"file://{OUT}/public/index.html", wait=3)
main = browser.text("main") or ""
check("the export opens from its folder and draws mission control", "Needs you" in main and "Latest completed work" in main, main[:300])
check("it holds no command, no copy control and no next step", not any(f"factory {word}" in (browser.text("body") or "") for word in ("approve", "run", "resume", "decide", "merge", "reject")) and browser.js("document.querySelectorAll('button[aria-label^=Copy]').length") == 0
      and "Next:" not in main)
check("it says that it is a public snapshot", "public snapshot" in (browser.text("#derived") or ""))
browser.js("location.hash = '#/workflows'", wait=1.2)
check("the workflow canvas is in it", browser.js("document.querySelectorAll('svg.workflow a.stage').length") == 14)
browser.click("a.stage[href*='TASK-0002'][href*='change_approval']")
side = browser.text("#inspector") or ""
check("a stage is inspected without a command", "Stage: Change approval" in side and "Next command" not in side and "factory" not in side, side[:300])
check("the timeline is in it", browser.js("document.querySelectorAll('#bottom svg.timeline-chart a.mark').length") >= 8)
browser.shot(f"{OUT}/export-workflows-1366x768.png")
browser.close()
finish()
