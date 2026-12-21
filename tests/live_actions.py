"""Create synthetic pilot cases only. Verify each final state against the real TMS."""

import json
import zipfile
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from app.agent import IST
from app.main import create_app
from app.store import Problem, now
from app.tms import matches


def check(kind, reason, language, turns):
    service = create_app().state.rescue
    api = service.api(service.pilot)
    item = api.call(
        "sandbox/ndr",
        body={
            "reason_code": reason,
            "language": language,
            "customer_name": "Synthetic Test",
        },
        operation=str(uuid4()),
    )
    case = service.start(
        item["awb"], service.pilot, "pilot", generated_ndr=item["ndr_id"]
    )
    if kind == "address":
        with zipfile.ZipFile(next(Path(".").glob("*dellivery_pack*.zip"))) as z:
            pins = {
                x["city"]: x["gold"]["pincode"]
                for x in (
                    json.loads(line)
                    for line in z.read("sample_conversations.jsonl").splitlines()
                )
                if x["gold"]["action"] == "address_update"
            }
        city = case["city"] if case["city"] in pins else next(iter(pins))
        turns = [
            "House 42, Test Road, near Test Arch, city "
            + city
            + ", pincode "
            + pins[city],
            "Yes",
        ]
    for turn in turns:
        service.message(case["id"], turn, "pilot")
    latest = service.get(case["id"])
    if not latest["actions"]:
        print(kind, "No action", latest["phase"])
        return False
    a = latest["actions"][-1]
    remote = api.shipment(item["awb"])
    ok = (
        a["status"] == "verified"
        and a["kind"] == kind
        and matches(kind, a["body"], remote, item["awb"])
    )
    print(kind, "read-back", ok, "phase", latest["phase"], flush=True)
    return ok


if __name__ == "__main__":
    import sys

    tomorrow = now().astimezone(IST).date() + timedelta(days=1)
    if tomorrow.weekday() == 6:
        tomorrow += timedelta(days=1)
    checks = [
        (
            "reattempt",
            "FUTURE_DELIVERY_REQUESTED",
            "hi",
            [str(tomorrow) + " शाम", "हाँ"],
        ),
        ("payment-mode", "COD_NOT_READY", "ta", ["ஆன்லைனில் செலுத்தலாமா?", "ஆம்"]),
        ("rto", "CUSTOMER_REFUSED", "en", ["Please return this parcel", "Yes"]),
        ("opt-out", "CUSTOMER_NOT_REACHABLE", "en", ["STOP"]),
        ("address", "ADDRESS_ISSUE", "en", []),
    ]
    failed = []
    for args in checks:
        if sys.argv[1:] and args[0] not in sys.argv[1:]:
            continue
        try:
            ok = check(*args)
        except Problem as e:
            print(args[0], e.code, flush=True)
            ok = False
        except Exception as e:
            print(args[0], type(e).__name__, flush=True)
            ok = False
        if not ok:
            failed.append(args[0])
    if failed:
        raise SystemExit("Verify: " + ", ".join(failed))
