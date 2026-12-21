"""In-memory dependencies for deterministic offline tests only."""

from copy import deepcopy
from threading import Lock

from app.service import Rescue
from app.store import Conflict, Store


class Memory:
    digest = Store.digest
    secret = b"test fixture only"

    def __init__(self):
        self.cases = {}
        self.suppressed = set()
        self.lock = Lock()

    def read(self, **filters):
        with self.lock:
            return next(
                (
                    deepcopy(c)
                    for c in self.cases.values()
                    if all(c[k] == v for k, v in filters.items())
                ),
                None,
            )

    def save(self, c, create=False):
        with self.lock:
            current = self.cases.get(c["id"])
            if current and (create or c["rev"] != current["rev"]):
                raise Conflict()
            c["rev"] += 1
            self.cases[c["id"]] = deepcopy(c)

    def suppress(self, c):
        self.suppressed.add(c["contact"])

    def blocked(self, c):
        return c["contact"] in self.suppressed

    def due(self):
        return [{"id": c["id"]} for c in self.cases.values() if c["due_at"]]


class Sandbox:
    def __init__(self, row):
        self.row = row
        self.tenant = "offline"
        self.writes = []
        self.remote = {
            "awb": "TEST",
            "status": "NDR",
            "payment_mode": "COD",
            "opted_out": False,
        }
        self.lose = False

    def ndr(self, awb):
        return {
            "brand": self.row.get("brand", "Test"),
            "reason_code": self.row["reason_code"],
            "address": {"city": self.row.get("city", "City")},
            "ndr_id": "one",
            "attempted_at": "2026-12-21T07:00:00Z",
            "customer": {
                "preferred_language": self.row.get("language", "en"),
                "phone": "dummy",
            },
        }

    def shipment(self, awb):
        return deepcopy(self.remote)

    def serviceable(self, pin):
        # Stub for field validation only. Actual serviceability requires the TMS.
        return (
            len(pin) == 6
            and pin.isascii()
            and pin.isdigit()
            and not pin.startswith("0")
        )

    def post(self, awb, a):
        from app.store import Problem

        self.writes.append(a)
        kind, b = a["kind"], a["body"]
        if kind == "reattempt":
            self.remote.update(status="REATTEMPT_SCHEDULED", next_attempt=b.copy())
        if kind == "address":
            self.remote["address"] = b.copy()
        if kind == "rto":
            self.remote["status"] = "RTO_CONFIRMED"
        if kind == "payment-mode":
            self.remote.update(payment_mode="PREPAID_PENDING", payment_link="fixture")
        if kind == "opt-out":
            self.remote["opted_out"] = True
        if self.lose:
            raise Problem()
        return self.shipment(awb)


def fixture(row=None):
    api = Sandbox(row or {"reason_code": "CUSTOMER_NOT_REACHABLE"})
    svc = Rescue(Memory(), None, {"TMS_API_KEY": "offline"})
    svc.api = lambda key: api
    c = svc.start("TEST", "offline", "pilot")
    return svc, api, c["id"]
