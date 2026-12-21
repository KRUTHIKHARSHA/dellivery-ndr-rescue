"""Populate empty local secrets. Never overwrite configured values or print keys."""

import os
import secrets
from pathlib import Path

import httpx
from cryptography.fernet import Fernet
from dotenv import dotenv_values, set_key

env = Path(__file__).resolve().parents[1] / ".env"
if not env.exists():
    raise SystemExit("Copy .env.example to .env before running this script.")
values = dotenv_values(env, interpolate=False)
for key in ("SECRET_KEY", "ENCRYPTION_KEY", "CRON_SECRET"):
    if not values.get(key):
        value = (
            Fernet.generate_key().decode()
            if key == "ENCRYPTION_KEY"
            else secrets.token_urlsafe(48)
        )
        set_key(str(env), key, value)
        print("Generated", key)

if not values.get("TMS_API_KEY") and os.getenv("CREATE_PILOT_TENANT") == "1":
    try:
        result = httpx.post(
            "https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants",
            json={"name": "rescue-pilot-" + secrets.token_hex(6)},
            timeout=15,
        )
        result.raise_for_status()
        set_key(str(env), "TMS_API_KEY", result.json()["api_key"])
        print("Configured isolated sandbox tenant")
    except Exception as error:
        raise SystemExit(
            f"Sandbox tenant setup failed: {type(error).__name__}"
        ) from None
