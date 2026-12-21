"""Explicit, four-language Gemini check using isolated synthetic TMS cases.

No original transcripts, shipment data or identifiers are printed. Run only with
an unbilled project. One model attempt per scenario, no automatic retries.
"""

import json
import sys
import zipfile
from datetime import timedelta
from pathlib import Path
from time import monotonic
from uuid import uuid4

import httpx

from app.agent import IST
from app.copybook import say
from app.interpret import Interpreter
from app.main import create_app
from app.store import Problem, now
from app.tms import matches

# Natural first turns ask for a recommendation without explicitly naming a slot.
SCENARIOS = {
    "en": (
        "I missed the courier. Could you try delivering my parcel again another day?",
        "schedule",
    ),
    "hi": ("मेरा पार्सल गलत जगह जा रहा है। डिलीवरी की जगह बदलना है।", "address"),
    "hinglish": (
        "Main ghar pe nahi tha, kya aap parcel dobara bhej sakte ho?",
        "schedule",
    ),
    "ta": ("உங்கள் உதவி குழுவுடன் பேச வேண்டும். யாராவது பேச முடியுமா?", "handoff"),
}


class Meter:
    def __init__(self):
        self.calls = 0
        self.client = httpx.Client()

    def post(self, url, **kwargs):
        if self.calls:
            raise AssertionError("second model call in one scenario")
        self.calls += 1
        started = monotonic()
        r = self.client.post(url, **kwargs)
        usage = r.json().get("usageMetadata", {}) if r.is_success else {}
        print(
            "Gemini",
            r.status_code,
            "seconds",
            round(monotonic() - started, 2),
            "input",
            usage.get("promptTokenCount"),
            "output",
            usage.get("candidatesTokenCount"),
            "total",
            usage.get("totalTokenCount"),
            flush=True,
        )
        return r


def check(svc, language, rows):
    lead, expected = SCENARIOS[language]
    meter = Meter()
    model = svc.interpret
    assert isinstance(model, Interpreter) and model.enabled
    original_client = model.client
    hints = []

    def observe(text):
        result = model(text)
        hints.append(result)
        return result

    api = svc.api(svc.pilot)
    reason = "ADDRESS_ISSUE" if expected == "address" else "CUSTOMER_NOT_REACHABLE"
    item = api.call(
        "sandbox/ndr",
        body={
            "reason_code": reason,
            "language": language,
            "customer_name": "Synthetic Conversation",
        },
        operation=str(uuid4()),
    )
    c = svc.start(item["awb"], svc.pilot, "pilot", generated_ndr=item["ndr_id"])
    cid = c["id"]

    def send(text):
        result = svc.message(cid, text, "pilot", str(uuid4()))
        current = svc.get(cid, "pilot")
        assert current["lang"] == language
        return result, current

    model.client = meter
    svc.interpret = observe
    try:
        reply, current = send(lead)
        print(language, "intent", hints, "phase", current["phase"], flush=True)
        assert hints == [expected] and meter.calls == 1 and not current["actions"]
        copy = {"handoff": "desk", "schedule": "when", "address": "address"}[expected]
        assert reply == [{"text": say(current, copy)}]
        if expected == "handoff":
            reply, current = send("சரி")
            assert current["owner"] == "desk" and not reply and not current["actions"]
            assert api.shipment(item["awb"])["status"] == "NDR"
            return
        if expected == "schedule":
            today = now().astimezone(IST).date()
            offset = 2 if (today + timedelta(days=1)).weekday() == 6 else 1
            sample = next(
                r
                for r in rows
                if r["language"] == language
                and r["gold"]["action"] == "reattempt"
                and r["gold"]["day_offset"] == offset
                and r["gold"]["slot"] == "morning"
            )
            proposal, confirm = sample["customer_turns"]
            _, current = send(proposal)
            assert current["phase"] == "confirm" and not current["actions"]
            _, current = send(
                "Actually the evening suits me better."
                if language == "en"
                else "Shaam ko bhejna please"
            )
            assert current["draft"] == {
                "date": str(today + timedelta(days=offset)),
                "slot": "evening",
            }
            kind = "reattempt"
        else:
            pins = {
                r["city"]: r["gold"]["pincode"]
                for r in rows
                if r["gold"]["action"] == "address_update"
            }
            city = c["city"] if c["city"] in pins else next(iter(pins))
            reply, current = send(
                "मकान 42, परीक्षण मार्ग, परीक्षण पार्क के पास, city "
                + city
                + ", पिनकोड 12345"
            )
            assert (
                reply == [{"text": say(current, "badpin")}] and not current["actions"]
            )
            _, current = send("सही पिनकोड " + pins[city])
            assert current["draft"]["landmark"] == "परीक्षण पार्क"
            confirm = "हाँ, सही है"
            kind = "address"
        assert current["phase"] == "confirm" and not current["actions"]
        _, current = send(confirm)
        assert len(current["actions"]) == 1
        action = current["actions"][0]
        assert action["kind"] == kind and action["status"] == "verified"
        assert matches(kind, action["body"], api.shipment(item["awb"]), item["awb"])
        assert meter.calls == 1
        print(language, "TMS read-back", current["phase"], flush=True)
    finally:
        model.client = original_client
        meter.client.close()
        svc.interpret = model


def run():
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    with zipfile.ZipFile(next(Path(".").glob("*dellivery_pack*.zip"))) as z:
        rows = [
            json.loads(line)
            for line in z.read("sample_conversations.jsonl").splitlines()
        ]
    languages = sys.argv[1:] or list(SCENARIOS)
    assert len(set(languages)) == len(languages) and set(languages) <= SCENARIOS.keys()
    svc = create_app().state.rescue
    if not svc.interpret.enabled:
        raise SystemExit(
            "Live check disabled. Verify Free tier before enabling Gemini."
        )
    failed = []
    for lang in languages:
        try:
            check(svc, lang, rows)
            print(lang, "PASS", flush=True)
        except Exception as exc:
            import traceback

            line = traceback.extract_tb(exc.__traceback__)[-1].lineno
            print(
                lang,
                "FAIL",
                exc.code if isinstance(exc, Problem) else type(exc).__name__,
                line,
                flush=True,
            )
            failed.append(lang)
    if failed:
        raise SystemExit("Review: " + ", ".join(failed))


if __name__ == "__main__":
    run()
