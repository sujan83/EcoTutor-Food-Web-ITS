"""Capture screenshots of the running app (streamlit run app.py --server.port 8599)."""
import sys, time
from playwright.sync_api import sync_playwright

URL = "http://localhost:8599"
OUT = "docs/figures/"


def wait(page, s=2.5):
    page.wait_for_timeout(int(s * 1000))
    page.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=30000) if False else None


def goto(page, label):
    page.locator('[data-testid="stSidebar"] label').filter(has_text=label).first.click()
    wait(page, 3)


def select(page, idx, text):
    page.locator('[data-testid="stMain"] [data-testid="stSelectbox"]').nth(idx).click()
    page.locator('[role="option"]').filter(has_text=text).first.click()
    wait(page, 2.5)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1.5)
    page.goto(URL); wait(page, 8)
    page.screenshot(path=OUT + "ui_signin.png")
    page.locator('input[type="text"]').first.fill("demo_learner")
    page.keyboard.press("Enter"); wait(page, 1)
    page.get_by_role("button", name="Start learning").click(); wait(page, 6)
    page.screenshot(path=OUT + "ui_tutor_question.png")

    # answer until a diagnosed misconception is shown (choose last option each time)
    for attempt in range(12):
        page.locator('[data-testid="stMain"] [data-testid="stRadio"] label').last.click()
        page.get_by_role("button", name="Check answer").click(); wait(page, 3)
        if page.locator("text=Possible misconception").count():
            page.get_by_text("Show the reasoning (teacher view)").click(); wait(page, 1.5)
            page.screenshot(path=OUT + "ui_tutor_misconception.png")
            break
        if attempt == 0:
            page.screenshot(path=OUT + "ui_tutor_feedback.png")
        page.get_by_role("button", name="Next question ➜").click(); wait(page, 3)

    goto(page, "Food web explorer")
    select(page, 1, "Red fox")
    for t in ["Tertiary consumer", "Omnivore"]:
        page.locator('[data-testid="stExpander"] summary').filter(has_text=t).first.click(); wait(page, 1)
    page.mouse.wheel(0, -3000); wait(page, 1)
    page.screenshot(path=OUT + "ui_explorer.png")
    select(page, 0, "UK pond"); wait(page, 2)
    page.screenshot(path=OUT + "ui_explorer_pond.png")

    goto(page, "What-if lab")
    select(page, 1, "Caterpillar")
    ms = page.locator('[data-testid="stMultiSelect"]').first
    for name in ["Blue tit", "Wood mouse"]:
        ms.click(); page.locator('[role="option"]').filter(has_text=name).first.click(); wait(page, 1)
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Remove it").click(); wait(page, 4)
    page.screenshot(path=OUT + "ui_whatif.png")

    goto(page, "My progress"); wait(page, 2)
    page.screenshot(path=OUT + "ui_progress.png", full_page=True)
    page.mouse.wheel(0, 900); wait(page, 1.5)
    page.screenshot(path=OUT + "ui_progress_2.png")

    goto(page, "Ontology inspector"); wait(page, 2)
    page.screenshot(path=OUT + "ui_inspector.png")
    page.mouse.wheel(0, 900); wait(page, 1.5)
    page.screenshot(path=OUT + "ui_inspector_2.png")
    b.close()
print("done")
