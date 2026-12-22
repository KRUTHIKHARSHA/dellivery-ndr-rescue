"""Each case is an encrypted document. A conditional update commits one whole turn."""

import hashlib
import hmac
import json
from datetime import UTC, datetime

import httpx
from cryptography.fernet import Fernet


def now():
    return datetime.now(UTC)


class Problem(Exception):
    def __init__(self, status=503, code="temporarily_unavailable"):
        super().__init__(code)
        self.status, self.code = status, code


class Conflict(Problem):
    def __init__(self):
        super().__init__(409, "case_changed")


class Store:
    def __init__(self, config):
        self.secret = config["SECRET_KEY"].encode()
        self.cipher = Fernet(config["ENCRYPTION_KEY"].encode())
        key = config["SUPABASE_SERVICE_ROLE_KEY"]
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = "Bearer " + key
        self.client = httpx.Client(
            base_url=config["SUPABASE_URL"].rstrip("/") + "/rest/v1/",
            headers=headers,
            timeout=8,
        )

    def digest(self, *parts):
        return hmac.new(
            self.secret, json.dumps(parts).encode(), hashlib.sha256
        ).hexdigest()

    def request(
        self, method, path, params=None, data=None, prefer="return=representation"
    ):
        try:
            r = self.client.request(
                method, path, params=params, json=data, headers={"Prefer": prefer}
            )
            if r.status_code == 409:
                raise Conflict()
            if not r.is_success:
                raise Problem()
            return r.json() if r.content else None
        except (httpx.HTTPError, ValueError):
            raise Problem() from None

    def reserve(self, tenant, ceiling, pause=0):
        return self.request(
            "POST",
            "rpc/ndr_reserve",
            data={"fingerprint_in": tenant, "ceiling_in": ceiling, "pause_in": pause},
        )

    def read(self, **filters):
        rows = self.request(
            "GET", "ndr_cases", {k: "eq." + v for k, v in filters.items()}
        )
        if not rows:
            return None
        return self.decode(rows[0])

    def decode(self, row):
        doc = json.loads(self.cipher.decrypt(row["envelope"].encode()))
        if (doc["id"], doc["tenant"], doc["rev"]) != (
            row["id"],
            row["tenant"],
            row["rev"],
        ):
            raise Problem()
        return doc

    def save(self, doc, create=False):
        revision = doc["rev"]
        updated = dict(doc, rev=revision + 1)
        row = {
            k: updated[k]
            for k in (
                "id",
                "tenant",
                "rev",
                "phase",
                "owner",
                "due_at",
                "ndr",
                "shipment",
            )
        }
        row["modified_at"] = now().isoformat()
        row["envelope"] = self.cipher.encrypt(
            json.dumps(updated, ensure_ascii=False).encode()
        ).decode()
        where = (
            None
            if create
            else {
                "id": "eq." + doc["id"],
                "rev": f"eq.{revision}",
                "tenant": "eq." + doc["tenant"],
            }
        )
        if not self.request("POST" if create else "PATCH", "ndr_cases", where, row):
            raise Conflict()
        doc["rev"] += 1

    def queue_version(self, tenant, offset, limit):
        rows = self.request(
            "GET",
            "ndr_cases",
            {
                "tenant": "eq." + tenant,
                "select": "id,rev",
                "order": "modified_at.desc,id",
                "offset": offset,
                "limit": limit,
            },
        )
        return self.page_tag(tenant, offset, rows)

    def page_tag(self, tenant, offset, rows):
        # Include all revisions in order, even when scope filtering hides a row.
        return (
            '"'
            + self.digest(
                "queue-v1", tenant, offset, [(r["id"], r["rev"]) for r in rows]
            )
            + '"'
        )

    def queue(self, tenant, offset=0, limit=50):
        rows = self.request(
            "GET",
            "ndr_cases",
            {
                "tenant": "eq." + tenant,
                "select": "id,tenant,rev,envelope",
                "order": "modified_at.desc,id",
                "offset": offset,
                "limit": limit,
            },
        )
        return [self.decode(row) for row in rows]

    def due(self, limit=10):
        return self.request(
            "GET",
            "ndr_cases",
            {
                "select": "id",
                "due_at": "lte." + now().isoformat(),
                "order": "due_at",
                "limit": limit,
            },
        )

    def blocked(self, doc):
        return bool(
            self.request(
                "GET",
                "ndr_suppression",
                {
                    "tenant": "eq." + doc["tenant"],
                    "contact": "eq." + doc["contact"],
                    "select": "contact",
                },
            )
        )

    def suppress(self, doc):
        self.request(
            "POST",
            "ndr_suppression",
            data={k: doc[k] for k in ("tenant", "contact")},
            prefer="resolution=ignore-duplicates,return=minimal",
        )
