"""Customer-facing projection of documented shipment events."""

from datetime import datetime

LABELS = {
    "BOOKED": "Order booked",
    "SHIPPED": "Shipped",
    "OUT_FOR_DELIVERY": "Out for delivery",
    "DELIVERED": "Delivered",
    "NDR": "Delivery issue reported",
    "NDR_REPORTED": "Delivery issue reported",
    "DELIVERY_FAILED": "Delivery attempt failed",
    "REATTEMPT_SCHEDULED": "Re-attempt scheduled",
    "ADDRESS_UPDATED": "Address updated",
    "PAYMENT_LINK_SENT": "Payment link issued",
    "RTO_CONFIRMED": "Return confirmed",
}


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.isoformat() if parsed.tzinfo else None
    except ValueError:
        return None


def project(shipment, attempted=None):
    events = []
    for entry in shipment.get("timeline") or []:
        if not isinstance(entry, dict):
            continue
        kind = entry.get("event")
        at = timestamp(entry.get("at"))
        if kind in LABELS and at:
            events.append({"label": LABELS[kind], "at": at})
    ndr_time = timestamp(attempted)
    if ndr_time and not any(e["label"] in (
        "Delivery issue reported", "Delivery attempt failed"
    ) for e in events):
        events.append({"label": "Delivery attempt failed", "at": ndr_time})
    events.sort(key=lambda item: datetime.fromisoformat(item["at"]))
    status = shipment.get("status")
    attempt = shipment.get("next_attempt") or {}
    date, slot = attempt.get("date"), attempt.get("slot")
    valid_attempt = None
    if status == "REATTEMPT_SCHEDULED" and isinstance(date, str) and slot in (
        "morning", "afternoon", "evening"
    ):
        try:
            valid_attempt = {"date": datetime.strptime(date, "%Y-%m-%d").date().isoformat(), "slot": slot}
        except ValueError:
            pass
    return {"status": LABELS.get(status), "events": events, "next_attempt": valid_attempt}
