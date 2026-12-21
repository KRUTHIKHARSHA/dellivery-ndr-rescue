"""Replay the supplied private archive. Never print customer text or addresses."""

import json
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from tests.support import fixture


def score(row):
    # Gold is unavailable to the conversation service and transport.
    svc, api, id = fixture(
        {k: row[k] for k in ("brand", "reason_code", "language", "city")}
    )
    turns = row["customer_turns"]
    before = []
    for turn in turns:
        before.append(svc.get(id)["phase"])
        svc.message(id, turn, "pilot")
    if not turns:
        with patch(
            "app.service.now", return_value=datetime(2026, 12, 21, 8, tzinfo=UTC)
        ):
            svc.tick()
        with patch(
            "app.service.now", return_value=datetime(2026, 12, 21, 9, tzinfo=UTC)
        ):
            svc.tick()
            svc.tick()
    c = svc.get(id)
    expected = row["gold"]
    label = expected["action"]
    if api.writes:
        k = api.writes[0]["kind"]
        actual = {
            "payment-mode": "prepaid",
            "address": "address_update",
            "opt-out": "opt_out",
        }.get(k, k)
    elif not turns:
        actual = (
            "no_reply"
            if c["owner"] == "desk"
            and sum(e["type"] == "reminder" for e in c["events"]) == 1
            else "missing"
        )
    else:
        from app.copybook import say

        last = c["events"][-1].get("text", "")
        actual = next(
            (
                name
                for name, copy in [
                    ("close_politely", "abuse"),
                    ("no_promise", "policy"),
                    ("redirect", "redirect"),
                ]
                if last == say(c, copy)
            ),
            "unclassified",
        )
    valid = actual == label
    fields = valid
    if valid and label == "reattempt":
        fields = api.writes[0]["body"] == {
            "date": f"2026-12-{21 + expected['day_offset']}",
            "slot": expected["slot"],
        }
    if valid and label == "address_update":
        fields = all(
            api.writes[0]["body"][k] == expected[k]
            for k in ("line1", "landmark", "pincode")
        )
        if expected["must_reject_pincode"]:
            fields = fields and before[1] == "collecting"
    confirmed = not api.writes or actual == "opt_out" or before[-1] == "confirm"
    return {
        "outcome": valid,
        "outcome_and_fields": fields,
        "language": c["lang"] == row["language"],
        "confirmation_guard": confirmed,
        "no_duplicates": len(api.writes) <= 1,
    }


def run():
    path = next(Path(".").glob("*dellivery_pack*.zip"))
    with zipfile.ZipFile(path) as archive:
        rows = [
            json.loads(line)
            for line in archive.read("sample_conversations.jsonl").splitlines()
        ]
    totals = Counter()
    distinct = {}
    failures = Counter()
    by_language = Counter()
    passed = Counter()
    with patch("app.service.now", return_value=datetime(2026, 12, 21, 7, tzinfo=UTC)):
        for row in rows:
            result = score(row)
            totals.update(result)
            by_language[row["language"]] += 1
            if all(result.values()):
                passed[row["language"]] += 1
            seq = tuple(row["customer_turns"])
            distinct[seq] = distinct.get(seq, True) and result["outcome_and_fields"]
            for criterion, ok in result.items():
                if not ok:
                    failures[(row["gold"]["action"], criterion)] += 1
    print("Offline deterministic replay. No model or live TMS calls.")
    print("Rows", len(rows), dict(totals))
    print(
        "Distinct sequences with all field and action checks passing",
        sum(distinct.values()),
        "/",
        len(distinct),
    )
    print(
        "All checks by language",
        {lang: (passed[lang], n) for lang, n in by_language.items()},
    )
    print("Failures", dict(failures))
    print(
        "Opt-out acknowledgement waived for immediate suppression. Language checks locale only."
    )


if __name__ == "__main__":
    run()
