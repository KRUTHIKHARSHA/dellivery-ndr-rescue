"""Local browser smoke. Use --offline to keep the synthetic case in memory."""

from pathlib import Path
from threading import Thread
from time import sleep

import uvicorn
from playwright.sync_api import sync_playwright

from app.main import create_app


def offline_app():
    from app.service import Rescue
    from tests.support import Memory, Sandbox

    class Cases(Memory):
        def queue(self, tenant, offset, limit):
            with self.lock:
                return list(self.cases.values())[offset : offset + limit]

    class Shipments(Sandbox):
        def call(self, path, *, body, operation):
            assert path == "sandbox/ndr"
            self.row = body
            return {"awb": "TEST", "ndr_id": "one"}

    shipments = Shipments({})
    service = Rescue(Cases(), None, {"TMS_API_KEY": "offline"})
    service.api = lambda key: shipments
    config = {"APP_ENV": "development", "SUPABASE_URL": "", "SUPABASE_ANON_KEY": ""}
    return create_app(config=config, rescue=service)


def check(offline=False):
    app = offline_app() if offline else create_app()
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
            base = "http://127.0.0.1:8178/"
            Path("test-results").mkdir(exist_ok=True)
            desk.goto(base + "desk")
            desk.locator("#signin").wait_for()
            desk.locator("#pilot").wait_for()
            assert not desk.locator("#shell").count()
            assert desk.evaluate("document.querySelector('.brand img').naturalWidth>0")
            desk.mouse.wheel(0, 1500)
            assert desk.evaluate("document.documentElement.scrollHeight <= innerHeight")
            desk.screenshot(path="test-results/login.png")
            # Both demo entrances must stay isolated from operator and chat APIs.
            requests = []

            def record(request):
                if "/api/config" not in request.url and request.resource_type in (
                    "fetch",
                    "xhr",
                ):
                    requests.append(request.method)

            desk.on("request", record)
            desk.goto(base + "desk.html?demo")
            desk.locator("#live.sample").wait_for()
            assert desk.url == base + "desk?demo"
            desk.locator("#exit").click()
            desk.locator("#demo").click()
            desk.locator("#live.sample").wait_for()
            assert not desk.locator("#login").count()
            assert desk.locator(".row").count() == 8
            assert desk.url == base + "desk?demo"
            desk.screenshot(path="test-results/demo.png")
            desk.select_option("#sorter", "old")
            assert desk.locator(".row .awb").first.inner_text() == "DEMO820101"
            desk.select_option("#sorter", "new")
            desk.keyboard.press("/")
            desk.keyboard.type("paper moon")
            assert desk.locator(".row").count() == 2
            assert desk.locator("nav .active span").inner_text() == "2"
            desk.click("[data-filter=desk]")
            desk.click("#clearFilters")
            desk.select_option("#reason", "ADDRESS_ISSUE")
            assert desk.locator(".row").count() == 1
            desk.click("#applied")
            desk.locator(".row").first.focus()
            desk.keyboard.press("ArrowDown")
            assert (
                desk.locator(".row")
                .nth(1)
                .evaluate("el => el===document.activeElement")
            )
            desk.keyboard.press("Home")
            desk.keyboard.press("Enter")
            desk.locator("#thread .confirm").wait_for()
            desk.locator(".caseheader a").click()
            desk.locator("#preview button").click()
            desk.locator("#take").click()
            assert desk.locator("#thread .send button").is_disabled()
            desk.locator("#thread .send input").fill("Demo only")
            desk.locator("#thread .send button").click()
            desk.locator(".message.operator").wait_for()
            desk.locator("#add").click()
            desk.locator("#newcase .primary").click()
            desk.locator("#thread .waiting").wait_for()
            assert desk.locator(".row").count() == 9
            desk.locator("#exit").click()
            desk.locator("#signin").wait_for()
            desk.set_viewport_size({"width": 375, "height": 812})
            desk.locator("#pilot").wait_for()
            desk.screenshot(path="test-results/login-mobile.png")
            desk.locator("summary").click()
            desk.locator("#fill").click()
            desk.locator("#submit").click()
            desk.locator("#live.sample").wait_for()
            assert desk.locator(".row").count() == 8
            assert desk.evaluate("document.documentElement.scrollWidth <= innerWidth")
            desk.locator("#exit").click()
            desk.locator("#signin").wait_for()
            desk.remove_listener("request", record)
            assert not requests
            print("Separate login, demo isolation and exit passed", flush=True)
            desk.set_viewport_size({"width": 1410, "height": 870})
            desk.locator("#pilot").click()
            desk.locator("#live.good").wait_for()
            assert desk.locator("#login").is_hidden()
            assert desk.evaluate("document.documentElement.scrollHeight <= innerHeight")
            desk.locator(".metric").first.click()
            desk.locator("#guide button").click()
            assert desk.url == base + "desk"
            print("Local dashboard ready", flush=True)
            desk.locator("#add").click()
            desk.locator("#newcase .primary").click()
            desk.locator("#open").wait_for(state="hidden", timeout=40000)
            desk.locator("#thread .waiting").wait_for()
            desk.locator(".row.active .waiting").wait_for()
            desk.locator("#thread .bubble").first.wait_for()
            desk.screenshot(path="test-results/desk.png")
            desk.set_viewport_size({"width": 360, "height": 760})
            desk.locator("#back").click()
            desk.locator(".row.active").click()
            desk.locator("#showDetails").click()
            desk.locator("#closeDetails").click()
            assert desk.evaluate("document.documentElement.scrollWidth <= innerWidth")
            desk.set_viewport_size({"width": 1410, "height": 870})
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
            reply = desk.locator("#thread .send input")
            reply.wait_for()
            reply.fill("Unsent draft")
            desk.locator("[data-tab=history]").click()
            desk.locator("[data-tab=messages]").click()
            assert reply.input_value() == "Unsent draft"
            chat.bring_to_front()
            chat.locator(".send input").fill("Yes")
            chat.locator(".send button").click()
            chat.locator(".message.customer").nth(1).wait_for()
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
            desk.locator("#exit").click()
            desk.locator("#signin").wait_for()
            desk.goto(base + "desk")
            desk.locator("#signin").wait_for()
            assert not desk.locator("#shell").count()
            assert not errors
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(5)


if __name__ == "__main__":
    try:
        from argparse import ArgumentParser

        parser = ArgumentParser(description=__doc__)
        parser.add_argument("--offline", action="store_true")
        check(offline=parser.parse_args().offline)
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
