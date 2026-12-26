"""Explicit Railway smoke test. Only uses a fresh sandbox tenant and shipment."""

from datetime import timedelta
from time import sleep
from uuid import UUID, uuid4

import httpx

from app.agent import IST
from app.store import now
from app.tms import BASE, matches

EVAL = "https://rescue-api-production.up.railway.app/api/eval/conversations"


def create(client, path, body, key=None):
    headers = {"Idempotency-Key": str(uuid4())}
    if key:
        headers["Authorization"] = "Bearer " + key
    for attempt in range(3):
        response = client.post(BASE + path, headers=headers, json=body)
        print(path, response.status_code, flush=True)
        if response.status_code < 500 or attempt == 2:
            response.raise_for_status()
            return response.json()
        sleep(2 ** (attempt + 1))


def check(client):
    tenant = create(client, "sandbox/tenants", {"name": "rescue-" + uuid4().hex[:10]})
    key = tenant["api_key"]
    shipment = create(
        client,
        "sandbox/ndr",
        {"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "customer_name": "Test"},
        key,
    )
    awb = shipment["awb"]
    response = client.post(EVAL, json={"tms_api_key": key, "awb": awb})
    print("Start", response.status_code, flush=True)
    response.raise_for_status()
    if not response.json()["messages"][0]["text"] or key in response.text:
        raise ValueError("Invalid opening")
    cid = UUID(response.json()["conversation_id"])

    def send(text):
        turn = client.post(f"{EVAL}/{cid}/messages", json={"text": text})
        print("Message", turn.status_code, flush=True)
        turn.raise_for_status()
        if key in turn.text:
            raise ValueError("Unexpected credentials")
        return [m["text"] for m in turn.json()["messages"]]

    day = now().astimezone(IST).date() + timedelta(days=1)
    if day.weekday() == 6:
        day += timedelta(days=1)
    expected = {"date": str(day), "slot": "morning"}
    proposal = " ".join(send(f"{day} morning")).lower()
    if not all(term in proposal for term in ("confirm", str(day), "morning")):
        raise ValueError("Unexpected proposal")

    # Send a duplicate only after independently verifying the first booking.
    for attempt in range(2):
        replies = send("Yes")
        for retry in range(3):
            result = client.get(
                BASE + "shipments/" + awb, headers={"Authorization": "Bearer " + key}
            )
            if result.status_code < 500 or retry == 2:
                break
            sleep(2 ** (retry + 1))
        result.raise_for_status()
        remote = result.json()
        count = sum(e["event"] == "REATTEMPT_SCHEDULED" for e in remote["timeline"])
        verified = matches("reattempt", expected, remote, awb)
        print("Matching slot", verified, "booking events", count, flush=True)
        if not verified or count != 1:
            raise ValueError("Unverified or duplicate booking")
        if attempt == 0 and not any("scheduled" in text.lower() for text in replies):
            raise ValueError("Missing booking confirmation")


if __name__ == "__main__":
    try:
        with httpx.Client(timeout=35) as client:
            check(client)
        print("Hosted booking and repeated confirmation passed")
    except Exception as exc:
        # Raw exceptions can contain private identifiers in request URLs.
        raise SystemExit("Hosted check failed: " + type(exc).__name__) from None
