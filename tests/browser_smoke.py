"""Explicit local browser smoke. Opens one fresh synthetic pilot case."""

from pathlib import Path
from threading import Thread
from time import sleep

import uvicorn
from playwright.sync_api import sync_playwright

from app.main import create_app


def check():
    app = create_app()
    runner = uvicorn.Server(
        uvicorn.Config(
            app, host="127.0.0.1", port=8178, access_log=False, log_level="error"
        )
    )
    thread = Thread(target=runner.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if runner.started:
                break
            sleep(0.1)
        assert runner.started
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            desk = browser.new_page(viewport={"width": 1410, "height": 870})
            errors = []
            desk.on("pageerror", lambda _: errors.append("desk"))
            desk.goto("http://127.0.0.1:8178/")
            desk.locator("#live.good").wait_for()
            print("Local dashboard ready", flush=True)
            desk.locator("#add").click()
            desk.locator("#newcase .primary").click()
            desk.locator("#open").wait_for(state="hidden", timeout=40000)
            desk.locator("#thread .waiting").wait_for()
            desk.locator(".row.active .waiting").wait_for()
            desk.locator("#thread .bubble").first.wait_for()
            Path("test-results").mkdir(exist_ok=True)
            desk.screenshot(path="test-results/desk.png")
            chat = browser.new_page(viewport={"width": 390, "height": 844})
            chat.on("pageerror", lambda _: errors.append("chat"))
            chat.goto(
                "http://127.0.0.1:8178/"
                + desk.locator("#thread a").get_attribute("href")
            )
            chat.locator(".agent").first.wait_for()
            from datetime import timedelta

            from app.agent import IST
            from app.store import now

            target = now().astimezone(IST).date() + timedelta(days=1)
            if target.weekday() == 6:
                target += timedelta(days=1)
            chat.locator(".send input").fill(str(target) + " morning please")
            chat.locator(".send button").click()
            chat.locator(".agent").nth(1).wait_for()
            assert "confirm" in chat.locator(".agent").nth(1).inner_text().lower()
            chat.screenshot(path="test-results/chat.png")
            print("Mobile chat and confirmation prompt ready", flush=True)
            desk.bring_to_front()
            desk.locator("#thread .confirm").wait_for()
            desk.locator("#take").click()
            desk.locator("#thread .send input").wait_for()
            chat.bring_to_front()
            chat.locator(".send input").fill("Yes")
            chat.locator(".send button").click()
            chat.locator(".bubble.customer").nth(1).wait_for()
            assert chat.locator(".agent").count() == 2
            desk.bring_to_front()
            desk.locator("#thread .send input").fill(
                "The desk is reviewing your request."
            )
            desk.locator("#thread .send button").click()
            desk.locator(".operator").wait_for()
            chat.bring_to_front()
            chat.locator(".operator").wait_for()
            print("Takeover, paused automation and operator reply passed", flush=True)
            assert not errors
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(5)


if __name__ == "__main__":
    try:
        check()
    except Exception as e:
        import traceback

        print(
            "Failed at browser test line",
            next(
                (
                    f.lineno
                    for f in traceback.extract_tb(e.__traceback__)
                    if f.name == "check"
                ),
                0,
            ),
        )
        raise SystemExit("Browser check failed: " + type(e).__name__) from None
