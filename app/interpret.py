"""Optional hint for unclear turns. Only allowlisted words can leave this module."""

import re
from collections import deque
from threading import Lock
from time import monotonic
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict

from .monitor import Monitor

# This list deliberately excludes digits, names, identifiers and location tokens.
SAFE = {
    "parcel",
    "drop",
    "location",
    "incorrect",
    "another",
    "later",
    "move",
    "retry",
    "dobara",
    "phir",
    "jagah",
    "badalna",
    "galat",
    "pata",
    "bhejna",
    "aana",
    "mujhe",
    "baat",
    "kisi",
    "team",
    "se",
    "karni",
    "hai",
    "nahi",
    "tha",
    "सामान",
    "पार्सल",
    "भेज",
    "भेजिए",
    "घर",
    "डिलीवरी",
    "दूसरे",
    "दिन",
    "कोई",
    "किसी",
    "से",
    "बाद",
    "करना",
    "चाहता",
    "है",
    "गलत",
    "जगह",
    "பார்சலை",
    "தர",
    "வர",
    "மறுபடியும்",
    "வேறு",
    "நாளில்",
    "வேண்டும்",
    "இடம்",
    "மாற்றம்",
    "இடத்தை",
    "மாற்ற",
    "கட்டணம்",
    "பணம்",
    "இல்லை",
    "உங்களிடம்",
    "யாராவது",
    "குழுவுடன்",
    "வீட்டில்",
    "இல்லாததால்",
    "கொண்டு",
    "want",
    "bring",
    "again",
    "package",
    "delivery",
    "deliver",
    "can",
    "change",
    "place",
    "wrong",
    "address",
    "other",
    "help",
    "someone",
    "speak",
    "support",
    "person",
    "agent",
    "need",
    "time",
    "available",
    "missed",
    "reschedule",
    "home",
    "come",
    "try",
    "reach",
    "send",
    "me",
    "different",
    "day",
    "shift",
    "ghar",
    "chahiye",
    "baad",
    "bhejo",
    "madad",
    "karo",
    "samay",
    "बात",
    "मदद",
    "फिर",
    "समय",
    "पता",
    "बदलना",
    "दोबारा",
    "மீண்டும்",
    "உதவி",
    "முகவரி",
    "நேரம்",
    "பேச",
    "விநியோகம்",
}


MODEL = "gemini-3.1-flash-lite"


class Hint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal["schedule", "address", "handoff", "unknown"]


def safe_tokens(text):
    return [t for t in re.split(r"[\s,!?।.]+", text.casefold()) if t in SAFE][:24]


class Interpreter:
    """One shared instance per web process. No paid fallback, tools or retries."""

    def __init__(self, config, client):
        self.monitor = Monitor()
        self.model = config.get("GEMINI_MODEL")
        self.key = config.get("GEMINI_API_KEY")
        self.enabled = bool(
            self.key
            and self.model == MODEL
            and config.get("GEMINI_FREE_TIER_CONFIRMED") == "true"
        )
        self.client = client
        self.lock = Lock()
        self.attempts = deque()
        self.pause_until = 0

    def reserve(self):
        with self.lock:
            now = monotonic()
            while self.attempts and self.attempts[0] <= now - 86400:
                self.attempts.popleft()
            if now < self.pause_until or len(self.attempts) >= 12:
                return False
            if len(self.attempts) >= 4 and self.attempts[-4] > now - 60:
                return False
            self.attempts.append(now)
            return True

    def __call__(self, text):
        tokens = safe_tokens(text)
        if not self.enabled or len(tokens) < 2:
            return None
        if not self.reserve():
            self.monitor.count("model_throttled")
            return None
        prompt = (
            "Classify these privacy-filtered delivery keywords in English, Hindi, "
            "Roman Hindi or Tamil. schedule means another delivery time or attempt. "
            "address means changing or correcting a delivery location. handoff means "
            "asking to speak to staff. Otherwise use unknown. Keywords: "
            + " ".join(tokens)
        )
        started = monotonic()
        success = False
        usage = None
        try:
            r = self.client.post(
                "https://generativelanguage.googleapis.com/v1beta/models/"
                + MODEL
                + ":generateContent",
                headers={"x-goog-api-key": self.key},
                timeout=12,
                follow_redirects=False,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0,
                        "maxOutputTokens": 128,
                        "responseMimeType": "application/json",
                        "responseJsonSchema": {
                            "type": "object",
                            "properties": {
                                "intent": {
                                    "type": "string",
                                    "enum": [
                                        "schedule",
                                        "address",
                                        "handoff",
                                        "unknown",
                                    ],
                                }
                            },
                            "required": ["intent"],
                        },
                    },
                },
            )
            if r.status_code in (401, 403, 429):
                with self.lock:
                    self.pause_until = monotonic() + 900
            if r.is_success:
                data = r.json()
                if not isinstance(data, dict):
                    return None
                usage = data.get("usageMetadata")
                content = data["candidates"][0]["content"]["parts"][0]["text"]
                hint = Hint.model_validate_json(content).intent
                success = True
                return hint
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            return None
        finally:
            self.monitor.record("model", started, success, usage)
        return None
