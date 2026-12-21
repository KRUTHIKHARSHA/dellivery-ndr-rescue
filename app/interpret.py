"""Optional hint for unclear turns. Only allowlisted words can leave this module."""

import re
from typing import Literal

import httpx
from pydantic import BaseModel

# This list deliberately excludes digits, names, identifiers and location tokens.
SAFE = {
    "want",
    "later",
    "bring",
    "again",
    "package",
    "parcel",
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
    "another",
    "available",
    "missed",
    "reschedule",
    "available",
    "home",
    "come",
    "try",
    "reach",
    "send",
    "me",
    "different",
    "day",
    "move",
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
    "மாற்ற",
    "நேரம்",
    "பேச",
    "விநியோகம்",
}


class Hint(BaseModel):
    intent: Literal["schedule", "address", "handoff", "unknown"]


def safe_tokens(text):
    return [t for t in re.split(r"[\s,!?।.]+", text.casefold()) if t in SAFE][:24]


class Interpreter:
    def __init__(self, config, client):
        self.model = config.get("GEMINI_MODEL")
        self.key = config.get("GEMINI_API_KEY")
        self.client = client

    def __call__(self, text):
        tokens = safe_tokens(text)
        if not self.key or self.model != "gemini-3.1-flash-lite" or len(tokens) < 2:
            return None
        prompt = (
            "Classify delivery keywords into schedule, address, handoff or unknown. Keywords: "
            + " ".join(tokens)
        )
        try:
            r = self.client.post(
                "https://generativelanguage.googleapis.com/v1beta/models/"
                + self.model
                + ":generateContent",
                headers={"x-goog-api-key": self.key},
                timeout=5,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0,
                        "responseMimeType": "application/json",
                        "responseJsonSchema": Hint.model_json_schema(),
                    },
                },
            )
            if r.is_success:
                content = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return Hint.model_validate_json(content).intent
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            return None
        return None
