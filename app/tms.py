"""Fixed-origin sandbox transport. Only reads are retried automatically."""

import random
import re
import time
from email.utils import parsedate_to_datetime

import httpx

from .store import Problem, now

BASE = "https://d2fx6o52qv8n2b.cloudfront.net/v1/"
KINDS = {"reattempt", "address", "rto", "payment-mode", "opt-out"}


def matches(kind, body, obj, awb):
    if obj.get("awb") != awb:
        return False
    if kind == "reattempt":
        slot = obj.get("next_attempt") or {}
        return obj.get("status") == "REATTEMPT_SCHEDULED" and all(
            slot.get(k) == body[k] for k in ("date", "slot")
        )
    if kind == "address":
        return all((obj.get("address") or {}).get(k) == v for k, v in body.items())
    if kind == "payment-mode":
        return obj.get("payment_mode") == "PREPAID_PENDING" and bool(
            obj.get("payment_link")
        )
    if kind == "rto":
        return obj.get("status") == "RTO_CONFIRMED"
    return kind == "opt-out" and obj.get("opted_out") is True


def cooldown(header):
    try:
        return max(1, int(header))
    except (ValueError, TypeError):
        try:
            return max(
                1, int((parsedate_to_datetime(header) - now()).total_seconds()) + 1
            )
        except (TypeError, ValueError, OverflowError):
            return 60


class TMS:
    def __init__(self, store, key, client, ceiling=28):
        self.store, self.client = store, client
        self.tenant = store.digest("tenant", key)
        self.headers = {"Authorization": "Bearer " + key}
        self.limit = min(30, int(ceiling))

    def call(self, path, params=None, body=None, operation=None, background=False):
        write = body is not None
        headers = self.headers.copy()
        if write:
            headers["Idempotency-Key"] = operation
        for i in range(1 if write else 3):
            if i:
                time.sleep(random.uniform(0.1, 0.4 * 2**i))
            if not self.store.reserve(
                self.tenant, min(12, self.limit) if background else self.limit
            ):
                raise Problem(429, "quota_busy")
            try:
                r = self.client.request(
                    "POST" if write else "GET",
                    BASE + path,
                    headers=headers,
                    params=params,
                    json=body,
                )
                if r.status_code == 429:
                    self.store.reserve(
                        self.tenant, self.limit, cooldown(r.headers.get("Retry-After"))
                    )
                    raise Problem(429, "quota_busy")
                if r.status_code >= 500 or r.status_code == 408:
                    continue
                if r.status_code in (401, 403):
                    raise Problem(403, "sandbox_auth_failed")
                if not r.is_success:
                    raise Problem(422, "sandbox_rejected")
                data = r.json()
                if isinstance(data, dict):
                    return data
            except (httpx.HTTPError, ValueError):
                continue
        raise Problem(503, "sandbox_unavailable")

    def shipment(self, awb):
        if not re.fullmatch("[A-Za-z0-9_-]{1,80}", awb):
            raise Problem(422, "invalid_awb")
        data = self.call("shipments/" + awb)
        if data.get("awb") != awb or not isinstance(data.get("opted_out"), bool):
            raise Problem(502, "unexpected_shipment")
        return data

    def ndr(self, awb):
        matches = [
            x
            for x in self.call("ndr", {"awb": awb}).get("data", [])
            if x.get("awb") == awb and x.get("status") == "open"
        ]
        if len(matches) != 1:
            raise Problem(409 if matches else 404, "no_unique_open_ndr")
        return matches[0]

    def page(self, number):
        return self.call(
            "ndr", {"page": number, "per_page": 50, "status": "open"}, background=True
        )

    def serviceable(self, pin):
        if not re.fullmatch("[1-9][0-9]{5}", pin):
            return False
        result = self.call("pincodes/" + pin)
        return (
            result.get("pincode") == pin
            and result.get("valid") is True
            and result.get("serviceable") is True
        )

    def post(self, awb, action):
        if action["kind"] not in KINDS:
            raise Problem(422, "unsupported_action")
        return self.call(
            "shipments/" + awb + "/" + action["kind"],
            body=action["body"],
            operation=action["key"],
        )
