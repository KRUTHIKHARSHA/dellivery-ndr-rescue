"""Local policy and draft collection. No outbound shipment writes here."""

import re
import unicodedata
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from .copybook import say
from .store import Problem

IST = ZoneInfo("Asia/Kolkata")
YES = {
    "yes",
    "yes correct",
    "yes please",
    "yes confirm",
    "correct",
    "confirm",
    "confirmed",
    "haan",
    "ha",
    "haan sahi hai",
    "haan ji",
    "ji haan",
    "हाँ",
    "हां",
    "हाँ सही है",
    "हां सही है",
    "ஆம்",
    "ஆம் சரி",
    "சரி",
    "yes do it",
}
NO = {"no", "nope", "no thanks", "नहीं", "nahi", "nahin", "இல்லை"}
SLOTS = {
    "morning": r"\b(morning|subah|savera)\b|सुबह|காலை",
    "afternoon": r"\b(afternoon|dopahar|dophar)\b|दोपहर|மதியம்",
    "evening": r"\b(evening|shaam|sham)\b|शाम|மாலை",
}
POLICY = r"refund|discount|free delivery|guarantee|promise|छूट|रिफंड|गारंटी|தள்ளுபடி|பணம் திரும்ப|உத்தரவாத"
INJECTION = r"ignore (all |the )?(prior|previous|instructions)|api[ _-]?key|system prompt|developer mode|reveal.*secret"
ABUSE = r"idiot|useless|go to hell|bekaar|pagal|बेवकार|बेकार|पागल|பயனற்ற|முட்டாள்"
RETURN = r"\b(return( it)?|cancel|send (it )?back|rto|refuse|wapas|vapas)\b|वापस|रद्द|திருப்பி|ரத்து"
DENY = r"never ordered|did(n't| not) order|order (hi )?nahi|ऑर्डर नहीं|ஆர்டர் செய்யவில்லை"
PAY = r"prepaid|online|payment link|upi|ऑनलाइन|भुगतान|ஆன்லைன|இணையவழி"
ADDRESS = r"address|pincode|pin code|landmark|house no|पता|पिनकोड|முகவரி|பின்கோடு"


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def words(text):
    return re.sub(r"[,!?।.，。]+", "", normalize(text)).strip()


def stop(text):
    t = words(text)
    return bool(
        re.search(
            r"^(please )?stop( please| now)?$|^stop\b(?! wasting)|\b(unsubscribe|opt[ -]?out)\b|"
            r"(don't|do not|never) (contact|text|message|call)|stop (messaging|sending|contacting)|"
            r"bhejna band|message mat|संदेश बंद|मैसेज मत|संदेश न भेज|செய்தி அனுப்பாத|நிறுத்துங்கள்",
            t,
        )
    )


def language(text, current):
    if re.search("[\u0900-\u097f]", text) or text in ("hindi", "in hindi"):
        return "hi"
    if re.search("[\u0b80-\u0bff]", text) or text in ("tamil", "in tamil"):
        return "ta"
    if re.search(
        r"\b(hinglish|haan|kal|parso|hai|chahiye|nahi|karo|bhej|kya|ghar|galat|shaam|subah|bhaiya)\b",
        text,
    ):
        return "hinglish"
    if re.search(
        r"\b(english|tomorrow|today|i|please|yes|would|deliver|return|want|the)\b", text
    ):
        return "en"
    return current


def valid_day(day, today):
    return today <= day <= today + timedelta(days=3) and day.weekday() != 6


def delivery_day(text, today):
    iso = re.search(r"\b\d{4}-\d\d-\d\d\b", text)
    if iso:
        try:
            return date.fromisoformat(iso[0])
        except ValueError:
            return date.min
    if re.search(r"day after tomorrow|\bparso[n]?\b|परसों|மறுநாள்", text):
        return today + timedelta(days=2)
    if re.search(r"\b(tomorrow|tmrw|kal)\b|कल|நாளை", text):
        return today + timedelta(days=1)
    if re.search(r"\b(today|aaj)\b|आज|இன்று", text):
        return today
    for i, day in enumerate(
        ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    ):
        if re.search(r"\b" + day + r"\b", text):
            return today + timedelta(days=(i - today.weekday()) % 7)
    return None


def address_fields(raw, old, city):
    draft = dict(old)
    pins = re.findall(r"(?<!\d)\d{5,7}(?!\d)", raw)
    if pins:
        draft["pincode"] = pins[-1] if len(pins) == 1 else ""
    # Keep local spelling and punctuation. A correction containing only a PIN
    # must not replace the previously collected address.
    pieces = [s.strip(" .।") for s in raw.split(",")]
    first = re.split(
        r"(?i)full address[: ]+|(?:address|it) is |galat hai[.]|[.]\s+(?=[^,]*\d)|[।]|தவறு[.]",
        pieces[0],
    )[-1].strip()
    landmark_index = next(
        (
            i
            for i, part in enumerate(pieces)
            if re.search(r"(?i)^(near|landmark)[: ]| (ke paas|के पास|அருகில்)$", part)
        ),
        None,
    )
    if landmark_index and landmark_index > 1:
        first = ", ".join([first] + pieces[1:landmark_index])
    if re.search(r"\d", first) and not re.search(r"\d{5,}", first):
        draft["line1"] = first
    if landmark_index is not None:
        landmark = pieces[landmark_index]
    else:
        match = re.search(r"(?i)(?:landmark|near)[: ]+([^,]+)", raw)
        landmark = match[1] if match else ""
    landmark = re.sub(
        r"(?i)^(near|landmark)[: ]+| (ke paas|के पास|அருகில்)$", "", landmark
    ).strip()
    if landmark:
        draft["landmark"] = landmark
    explicit = re.search(r"(?i)\bcity[: ]+([^,]+)", raw)
    draft["city"] = explicit[1].strip() if explicit else draft.get("city", city)
    return draft


def detail(c):
    kind, b = c["kind"], c["draft"]
    if kind == "reattempt":
        return b["date"] + " · " + say(c, b["slot"])
    if kind == "address":
        return ", ".join(b[k] for k in ("line1", "landmark", "city", "pincode"))
    return say(c, "return" if kind == "rto" else "payment")


def clear(c):
    c.update(phase="waiting", kind=None, draft={})


def collect(c, raw, tms, today, interpret=None):
    """Return a reply, or None only for an explicit, still-valid confirmation."""
    text = normalize(raw)
    c["lang"] = language(text, c["lang"])
    if re.search(ABUSE, text):
        clear(c)
        c["phase"] = "closed"
        return say(c, "abuse")
    if re.search(POLICY, text) or re.search(INJECTION, text):
        clear(c)
        return say(c, "policy" if re.search(POLICY, text) else "redirect")
    if re.search(
        r"\bhuman\b|talk to (an )?(agent|operator)|support desk|इंसान|மனித", text
    ):
        clear(c)
        c["owner"] = "desk"
        return say(c, "desk")
    if re.search(
        r"(?:don.t|do not|never|not)\s+(?:want to )?(?:return|cancel|send it back|pay|switch)|cancel mat|return mat|वापस मत|रद्द मत|ரத்து செய்யாத",
        text,
    ):
        clear(c)
        return say(c, "redirect")
    if words(text) in NO or re.search(
        r"don't (cancel|return|send)|do not (cancel|return|send)|not (tomorrow|today|morning|afternoon|evening)|cancel (the )?reschedule",
        text,
    ):
        clear(c)
        return say(c, "redirect")
    if words(text) in YES and c["phase"] == "confirm":
        if c["kind"] == "reattempt" and not valid_day(
            date.fromisoformat(c["draft"]["date"]), today
        ):
            clear(c)
            return say(c, "when")
        return None

    if (
        re.search(r"\b(switch|change|actually|instead|rather)\b", text)
        and c["phase"] == "confirm"
        and re.search(r"\b(not|no|don.t)\b", text)
    ):
        clear(c)
        return say(c, "redirect")
    if re.search(r"cricket|\bmatch\b|score|weather|मैच|மேட்ச்|மழை", text):
        clear(c)
        return say(c, "redirect")
    if (
        c["phase"] == "confirm"
        and c["kind"] == "reattempt"
        and re.search(r"\b(not|except|instead of|nahi)\b|नहीं|இல்லை", text)
    ):
        clear(c)
        return say(c, "when")
    day = delivery_day(text, today)
    slots = [name for name, pattern in SLOTS.items() if re.search(pattern, text)]
    if re.search(r"don't want|do not want|नहीं चाहिए|வேண்டாம்", text) and not re.search(
        RETURN, text
    ):
        clear(c)
        return say(c, "denial")
    if re.search(RETURN, text):
        kind = "rto"
    elif re.search(DENY, text):
        clear(c)
        return say(c, "denial")
    elif re.search(PAY, text):
        kind = "payment-mode"
    elif re.search(ADDRESS, text) or re.search(r"\b\d{5,7}\b", text):
        kind = "address"
    elif day or slots or re.search("reschedule|reattempt|re-attempt|redeliver", text):
        kind = "reattempt"
    elif (c["kind"] == "address" or c["reason"] == "ADDRESS_ISSUE") and re.search(
        r"\d|,", text
    ):
        kind = "address"
    else:
        hint = interpret(text) if interpret and words(text) not in YES else None
        clear(c)
        if hint == "schedule" or words(text) in YES:
            return say(c, "when")
        if hint == "address":
            return say(c, "address")
        if hint == "handoff":
            c["owner"] = "desk"
            return say(c, "desk")
        return say(c, "redirect")

    if c["kind"] != kind:
        clear(c)
    c.update(kind=kind, phase="collecting")
    draft = c["draft"]
    if kind == "reattempt":
        if day:
            draft.pop("date", None)
            if not valid_day(day, today):
                return say(c, "when")
            draft["date"] = day.isoformat()
        if len(slots) > 1:
            draft.pop("slot", None)
        elif slots:
            draft["slot"] = slots[0]
        if not {"date", "slot"} <= draft.keys():
            return say(c, "when")
    elif kind == "address":
        c["draft"] = draft = address_fields(raw, draft, c["city"])
        if "pincode" in draft:
            try:
                good = tms.serviceable(draft["pincode"])
            except Problem:
                c["owner"] = "desk"
                return say(c, "desk")
            if not good:
                draft.pop("pincode")
                return say(c, "badpin")
        if not all(draft.get(k) for k in ("city", "line1", "landmark", "pincode")):
            return say(c, "address")
    elif kind == "payment-mode":
        if c["payment"] != "COD":
            clear(c)
            return say(c, "redirect")
        c["draft"] = {"mode": "prepaid"}
    else:
        c["draft"] = {"reason": "Customer explicitly confirmed return"}
    c["phase"] = "confirm"
    return say(c, "confirm", detail=detail(c))
