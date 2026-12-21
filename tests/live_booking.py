"""Explicit integration check. Creates a new sandbox tenant and synthetic records."""

from datetime import timedelta
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from fastapi.testclient import TestClient

from app.agent import IST
from app.main import create_app
from app.store import now
from app.tms import BASE


class DropFirstBooking(httpx.HTTPTransport):
    lost = False
    writes = 0

    def handle_request(self, request):
        result = super().handle_request(request)
        if request.url.path.endswith("/reattempt"):
            self.writes += 1
            if result.status_code == 200 and not self.lost:
                self.lost = True
                result.close()
                raise httpx.ReadTimeout("simulated lost response")
        return result


def check():
    cfg = dict(
        dotenv_values(".env", interpolate=False),
        ENABLE_EVAL_API="true",
        GEMINI_MODEL="",
    )
    app = create_app(cfg)
    svc = app.state.rescue
    drop = DropFirstBooking()
    svc.client = httpx.Client(transport=drop, timeout=12)
    tenant = httpx.post(
        BASE + "sandbox/tenants", json={"name": "smoke-" + uuid4().hex[:10]}, timeout=10
    )
    tenant.raise_for_status()
    key = tenant.json()["api_key"]
    api = svc.api(key)
    n = api.call(
        "sandbox/ndr",
        body={
            "reason_code": "CUSTOMER_NOT_REACHABLE",
            "language": "en",
            "customer_name": "Smoke Test",
        },
        operation=str(uuid4()),
    )
    awb = n["awb"]
    target = now().astimezone(IST).date() + timedelta(days=1)
    if target.weekday() == 6:
        target += timedelta(days=1)
    with TestClient(app) as web:
        path = "/api/eval/conversations"
        response = web.post(path, json={"awb": awb, "tms_api_key": key})
        print("Eval start", response.status_code, flush=True)
        assert response.status_code == 200 and response.json()["messages"]
        cid = response.json()["conversation_id"]
        path += "/" + cid + "/messages"
        for text in (f"{target} morning", "Yes", "Yes"):
            response = web.post(path, json={"text": text})
            print(
                "Eval turn",
                response.status_code,
                "replies",
                len(response.json().get("messages", [])),
                flush=True,
            )
            assert response.status_code == 200
        remote = api.shipment(awb)
        count = sum(e["event"] == "REATTEMPT_SCHEDULED" for e in remote["timeline"])
        print(
            "Dropped real booking response",
            drop.lost,
            "POST count",
            drop.writes,
            "schedule events",
            count,
        )
        assert remote["next_attempt"] == {"date": str(target), "slot": "morning"}
        assert drop.lost and drop.writes == count == 1
        case = create_app(cfg).state.rescue.get(cid, "eval")
        assert case["phase"] == "scheduled"
        assert any(e["type"] == "reconciliation_read" for e in case["events"])
        assert key not in str(response.json())
        print("Restart read-back and reconciliation passed")


if __name__ == "__main__":
    try:
        check()
    except Exception as exc:
        raise SystemExit("Live check failed: " + type(exc).__name__) from None
