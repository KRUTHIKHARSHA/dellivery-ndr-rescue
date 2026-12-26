"""Conversation commands. Persist intent before I/O, then reconcile by action ID."""

import re
from datetime import date, timedelta
from uuid import uuid4

from . import agent
from .copybook import LANGS, opening, say
from .monitor import Monitor
from .policy import policy
from .store import Conflict, Problem, now
from .tms import TMS, matches

SUCCESS = {
    "reattempt": "scheduled",
    "address": "updated",
    "rto": "returned",
    "payment-mode": "prepaid",
    "opt-out": "opted_out",
}
FINAL = set(SUCCESS.values()) | {"closed"}


def after(seconds):
    return (now() + timedelta(seconds=seconds)).isoformat()


def event(c, name, text=None):
    entry = {"at": now().isoformat(), "type": name}
    if text:
        entry["text"] = text
    c["events"].append(entry)


def replies(c, start):
    return [{"text": e["text"]} for e in c["events"][start:] if e["type"] == "agent"]


class Rescue:
    def __init__(self, store, client, settings, interpret=None):
        self.store, self.client, self.config, self.interpret = (
            store,
            client,
            settings,
            interpret,
        )
        self.monitor = getattr(interpret, "monitor", None) or Monitor()
        self.pilot = settings["TMS_API_KEY"]

    def api(self, key):
        return TMS(
            self.store,
            key,
            self.client,
            int(self.config.get("TMS_RATE_LIMIT_PER_MINUTE", 28)),
        )

    def get(self, id, scope=None):
        c = self.store.read(id=str(id))
        if not c or (scope and c["scope"] != scope):
            raise Problem(404, "unknown_case")
        if c["scope"] == "pilot" and c["tenant"] != self.api(self.pilot).tenant:
            raise Problem(404, "unknown_case")
        return c

    def start(self, awb, key, scope, *, generated_ndr=None):
        api = self.api(key)
        n = api.ndr(awb)
        tenant = api.tenant
        ndr = self.store.digest(scope, n["ndr_id"])
        existing = self.store.read(tenant=tenant, ndr=ndr)
        if existing:
            if existing["phase"] == "opted_out" or self.store.blocked(existing):
                raise Problem(409, "suppressed")
            return existing
        remote = api.shipment(awb)
        if (
            remote["opted_out"]
            or remote.get("status") != "NDR"
            or remote.get("next_attempt")
        ):
            raise Problem(409, "shipment_unavailable")
        # The sandbox generator reuses one phone across unrelated test cases.
        # Only isolate a new synthetic identity when this server just created it.
        # Never accept this marker from customer or evaluator request bodies.
        synthetic = (
            scope == "pilot"
            and generated_ndr is not None
            and generated_ndr == n["ndr_id"]
        )
        contact = (
            self.store.digest(tenant, "demo", awb)
            if synthetic
            else self.store.digest(tenant, n["customer"]["phone"])
        )
        pref = n["customer"].get("preferred_language")
        c = {
            "id": str(uuid4()),
            "scope": scope,
            "rev": 0,
            "tenant": tenant,
            "key": key,
            "awb": awb,
            "ndr": ndr,
            "shipment": self.store.digest(tenant, awb),
            "contact": contact,
            "synthetic": synthetic,
            "brand": n["brand"],
            "city": n["address"]["city"],
            "reason": n["reason_code"],
            "attempted": n["attempted_at"],
            "lang": pref if pref in LANGS else "en",
            "payment": remote["payment_mode"],
            "owner": "bot",
            "phase": "waiting",
            "draft": {},
            "kind": None,
            "events": [],
            "actions": [],
            "inbox": [],
            "created": now().isoformat(),
            "due_at": after(int(self.config.get("REMINDER_DELAY_MINUTES", 30)) * 60),
        }
        if self.store.blocked(c):
            raise Problem(409, "suppressed")
        event(c, "ndr_received")
        rule = policy(c["brand"])
        if c["lang"] not in rule.languages:
            c.update(owner="desk", due_at=None)
            msg = say(c, "desk")
            event(c, "language_handoff")
        else:
            msg = opening(c)
            if rule.tone == "warm":
                msg = (
                    {
                        "en": "Hello!",
                        "hi": "नमस्ते!",
                        "hinglish": "Namaste!",
                        "ta": "வணக்கம்!",
                    }[c["lang"]]
                    + " "
                    + msg
                )
        if pref not in LANGS:
            msg += " English / हिंदी / Hinglish / தமிழ்"
        event(c, "agent", msg)
        try:
            self.store.save(c, create=True)
        except Conflict:
            c = self.store.read(tenant=tenant, ndr=ndr)
            if not c or c["phase"] == "opted_out":
                raise
        return c

    def message(self, id, raw, scope, mid=None):
        # Only retry optimistic conflicts before a write intent has been committed.
        for _ in range(3):
            c = self.get(id, scope)
            if mid and mid in c["inbox"] and not agent.stop(raw):
                return []
            if c["phase"] == "opted_out":
                return []
            stopping = agent.stop(raw)
            if stopping:
                self.store.suppress(c)
            elif self.store.blocked(c):
                return []
            if mid:
                c["inbox"] = (c["inbox"] + [mid])[-100:]
            start = len(c["events"])
            event(c, "customer", raw)
            action = None
            if stopping:
                event(c, "opt_out")
                c["phase"] = "opted_out"
                action = self.prepare(c, "opt-out", {})
            elif c["phase"] in ("executing", "uncertain") or c["owner"] == "desk":
                # Acknowledge follow-ups while a post-booking review is pending.
                # Once an operator responds, leave the conversation to the desk.
                recent = next(
                    (e["type"] for e in reversed(c["events"][:-1])
                     if e["type"] in ("review_requested", "operator", "human_takeover", "bot_resumed")),
                    None,
                )
                if c["owner"] == "desk" and recent == "review_requested":
                    event(c, "agent", say(c, "review_pending"))
            elif c["phase"] in FINAL:
                if agent.words(raw) not in agent.YES:
                    c["owner"] = "desk"
                    event(c, "review_requested")
                    event(c, "agent", say(c, "review_ack"))
            else:
                c["due_at"] = None
                reply = agent.collect(
                    c,
                    raw,
                    self.api(c["key"]),
                    now().astimezone(agent.IST).date(),
                    self.interpret,
                )
                rule = policy(c["brand"])
                if (c["kind"] and c["kind"] not in rule.actions) or c[
                    "lang"
                ] not in rule.languages:
                    agent.clear(c)
                    c["owner"] = "desk"
                    event(c, "policy_restricted")
                    reply = say(c, "desk")
                if reply is None:
                    event(c, "confirmed")
                    c["phase"] = "executing"
                    action = self.prepare(c, c["kind"], c["draft"])
                else:
                    if c["phase"] == "confirm":
                        event(c, "proposal_ready")
                    if c["owner"] == "desk":
                        event(c, "handoff")
                    event(c, "agent", reply)
            try:
                self.store.save(c)
            except Conflict:
                # A concurrent edit must never turn an old yes into consent to a new draft.
                if agent.words(raw) in agent.YES:
                    return []
                continue
            if action:
                return self.execute(c, action)
            return replies(c, start)
        raise Conflict()

    def prepare(self, c, kind, body):
        a = {
            "key": str(uuid4()),
            "kind": kind,
            "body": body.copy(),
            "status": "executing",
            "created": now().isoformat(),
        }
        c["actions"].append(a)
        c["due_at"] = after(90)
        event(c, "requested_" + kind)
        return a

    def execute(self, c, a, recover=False):
        api = self.api(c["key"])
        kind, body = a["kind"], a["body"]
        outcome = "uncertain"
        trace = []
        try:
            remote = api.shipment(c["awb"])
            if matches(kind, body, remote, c["awb"]):
                outcome = "verified"
                trace.append("matched_remote_state")
            elif recover and kind != "opt-out":
                trace.append("reconciliation_inconclusive")
            elif kind != "opt-out" and (
                kind not in policy(c["brand"]).actions
                or remote["opted_out"]
                or remote["status"] != "NDR"
                or remote.get("next_attempt")
                or self.store.blocked(c)
            ):
                trace.append("shipment_changed")
            elif (
                kind == "reattempt"
                and not agent.valid_day(
                    date.fromisoformat(body["date"]), now().astimezone(agent.IST).date()
                )
                or kind == "address"
                and not api.serviceable(body["pincode"])
            ):
                outcome = "rejected"
            elif kind == "payment-mode" and remote["payment_mode"] != "COD":
                trace.append("payment_changed")
            else:
                latest = self.get(c["id"])
                if kind == "opt-out" or (
                    latest["owner"] == "bot"
                    and latest["phase"] == "executing"
                    and latest["rev"] == c["rev"]
                ):
                    try:
                        response = api.post(c["awb"], a)
                        if matches(kind, body, response, c["awb"]):
                            outcome = "verified"
                    except Problem as err:
                        trace.append(err.code)
                        if err.status == 422:
                            outcome = "rejected"
                    if outcome == "uncertain":
                        trace.append("reconciliation_read")
                        if matches(kind, body, api.shipment(c["awb"]), c["awb"]):
                            outcome = "verified"
                else:
                    trace.append("dispatch_cancelled")
        except Problem as err:
            trace.append(err.code)
        return self.finish(c["id"], a, trace, outcome, recover)

    def finish(self, id, a, trace, outcome, recover):
        for _ in range(3):
            c = self.get(id)
            entry = next(i for i in c["actions"] if i["key"] == a["key"])
            if entry["status"] in ("verified", "rejected"):
                return []
            start = len(c["events"])
            entry["status"] = outcome
            entry["checks"] = entry.get("checks", 0) + 1
            for name in trace:
                event(c, name)
            kind = a["kind"]
            event(c, kind + "_" + outcome)
            if kind == "opt-out":
                c["due_at"] = None if outcome == "verified" else after(300)
                if outcome != "verified":
                    entry["status"] = "uncertain"
            elif c["phase"] != "opted_out":
                c["due_at"] = None
                if outcome == "verified":
                    c["phase"] = SUCCESS[kind]
                    text = say(c, c["phase"], detail=agent.detail(c))
                    event(c, "resolution_recorded")
                else:
                    c["phase"] = "uncertain" if outcome == "uncertain" else "review"
                    if outcome == "uncertain" and entry["checks"] < 3:
                        c["due_at"] = after(90)
                    text = say(c, "uncertain" if outcome == "uncertain" else "desk")
                if c["owner"] == "bot" and not recover and not self.store.blocked(c):
                    event(c, "agent", text)
                if outcome != "verified":
                    c["owner"] = "desk"
                    event(c, "handoff")
            try:
                self.store.save(c)
                self.monitor.count(a["kind"] + "_" + entry["status"])
                return replies(c, start)
            except Conflict:
                continue
        raise Conflict()

    def desk(self, id, command, text=""):
        c = self.get(id, "pilot")
        if c["phase"] == "opted_out" or self.store.blocked(c):
            raise Problem(409, "suppressed")
        if command == "take":
            c["owner"] = "desk"
            if c["phase"] not in ("executing", "uncertain"):
                c["due_at"] = None
            event(c, "human_takeover")
        elif (
            command == "resume"
            and c["owner"] == "desk"
            and c["phase"] in ("waiting", "collecting", "confirm")
        ):
            c["owner"] = "bot"
            agent.clear(c)
            event(c, "bot_resumed")
        elif command == "send" and c["owner"] == "desk" and text.strip():
            if re.search(agent.POLICY, agent.normalize(text)):
                raise Problem(422, "restricted_message")
            event(c, "operator", text)
        else:
            raise Conflict()
        self.store.save(c)

    def tick(self):
        failure = None
        for item in self.store.due():
            try:
                c = self.get(item["id"])
                if not c["due_at"] or c["due_at"] > now().isoformat():
                    continue
                if c["phase"] in ("executing", "uncertain", "opted_out"):
                    c["due_at"] = after(120)
                    self.store.save(c)
                    self.execute(c, c["actions"][-1], recover=True)
                elif self.store.blocked(c):
                    c.update(phase="opted_out", due_at=None)
                    event(c, "contact_suppressed")
                    self.store.save(c)
                elif c["owner"] == "bot":
                    if any(e["type"] == "reminder" for e in c["events"]):
                        c.update(owner="desk", due_at=None)
                        event(c, "handoff")
                    elif not any(e["type"] == "customer" for e in c["events"]):
                        event(c, "reminder")
                        event(c, "agent", say(c, "reminder"))
                        delay = int(
                            self.config.get("HUMAN_ESCALATION_MINUTES", 60)
                        ) - int(self.config.get("REMINDER_DELAY_MINUTES", 30))
                        c["due_at"] = after(max(1, delay) * 60)
                    self.store.save(c)
            except Conflict:
                continue
            except Problem as err:
                failure = err
        if failure:
            raise failure
