"""Bounded feed scans. Historical seeds are available by AWB without mass outreach."""

from datetime import datetime, timedelta

from .service import after
from .store import Problem, now


def scan(service):
    store = service.store
    api = service.api(service.pilot)
    tenant = api.tenant
    where = {"tenant": "eq." + tenant}
    scans = store.request("GET", "ndr_scans", where)
    if not scans:
        scans = store.request("POST", "ndr_scans", data={"tenant": tenant})
    cursor = scans[0]
    if datetime.fromisoformat(cursor["next_run"]) > now():
        return 0
    # Reclaim an interrupted scan after its short lease expires.
    lease = after(90)
    claimed = store.request(
        "PATCH",
        "ndr_scans",
        dict(where, next_run="eq." + cursor["next_run"]),
        {"next_run": lease},
    )
    if not claimed:
        return 0
    page, count = cursor["page"], 0
    cutoff = datetime.fromisoformat(cursor["started_at"]) - timedelta(minutes=30)
    for _ in range(6):
        batch = api.page(page)
        for n in batch["data"]:
            if datetime.fromisoformat(n["attempted_at"]) < cutoff:
                continue
            if store.read(tenant=tenant, ndr=store.digest("pilot", n["ndr_id"])):
                continue
            try:
                service.start(n["awb"], service.pilot, "pilot")
                count += 1
            except Problem as exc:
                if exc.status not in (404, 409):
                    raise
        page = batch["next_page"]
        if page is None:
            break
    store.request(
        "PATCH",
        "ndr_scans",
        dict(where, next_run="eq." + lease),
        {
            "page": page or 1,
            "next_run": after(
                60
                if page
                else 60 * int(service.config.get("NDR_POLL_INTERVAL_MINUTES", 5))
            ),
        },
    )
    return count
