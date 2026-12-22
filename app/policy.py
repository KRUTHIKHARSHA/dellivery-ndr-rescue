"""Optional per-brand restrictions. Never let a policy enable arbitrary TMS actions."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .copybook import LANGS
from .tms import KINDS


class Brand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actions: set[Literal["reattempt", "address", "rto", "payment-mode"]] = KINDS - {
        "opt-out"
    }
    languages: set[Literal["en", "hi", "hinglish", "ta"]] = set(LANGS)
    tone: Literal["neutral", "warm"] = "neutral"


@lru_cache
def rules():
    raw = json.loads(
        (Path(__file__).with_name("brands.json")).read_text(encoding="utf8")
    )
    return {
        brand.casefold(): Brand.model_validate(config) for brand, config in raw.items()
    }


def policy(brand):
    policies = rules()
    return policies.get(" ".join(brand.casefold().split()), policies["*"])
