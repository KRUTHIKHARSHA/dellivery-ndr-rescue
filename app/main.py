import hashlib
import hmac
import logging
import os
from functools import lru_cache
from pathlib import Path
from time import monotonic, time
from typing import Literal
from uuid import UUID, uuid4

import httpx
from dotenv import dotenv_values
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from .access import Admission, check_invite, invite
from .agent import stop
from .interpret import Interpreter
from .jobs import run_jobs
from .service import Rescue, replies
from .store import Problem, Store

ROOT = Path(__file__).resolve().parents[1]
for name in ("httpx", "httpcore", "uvicorn.access"):
    logging.getLogger(name).disabled = True


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Lookup(Input):
    awb: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")


class Start(Lookup):
    tms_api_key: str = Field(min_length=1, max_length=512, pattern=r"^[!-~]+$")


class Message(Input):
    text: str = Field(min_length=1, max_length=1200)


class Control(Input):
    command: Literal["take", "resume", "send"]
    text: str = Field(default="", max_length=1200)


class Example(Input):
    reason: Literal[
        "CUSTOMER_NOT_REACHABLE",
        "FUTURE_DELIVERY_REQUESTED",
        "ADDRESS_ISSUE",
        "COD_NOT_READY",
        "CUSTOMER_REFUSED",
    ]
    language: Literal["en", "hi", "ta", "hinglish"]


def public(c, desk=False):
    data = {
        k: c[k]
        for k in (
            "id",
            "awb",
            "phase",
            "owner",
            "brand",
            "lang",
            "reason",
            "created",
            "attempted",
        )
    }
    data["synthetic"] = c.get("synthetic", False)
    data["events"] = [e for e in c["events"] if desk or "text" in e]
    return data


def create_app(config=None, rescue=None):
    cfg = (
        config
        if config is not None
        else {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
    )
    if not rescue and (
        cfg.get("APP_ENV") != "development" or os.getenv("RAILWAY_ENVIRONMENT")
    ):
        required = (
            "TMS_API_KEY",
            "SUPABASE_SERVICE_ROLE_KEY",
            "SUPABASE_URL",
            "SUPABASE_ANON_KEY",
            "ADMIN_EMAIL",
            "ENCRYPTION_KEY",
            "SECRET_KEY",
            "CRON_SECRET",
            "FRONTEND_URL",
        )
        if (
            any(not (cfg.get(name) or "").strip() for name in required)
            or not cfg["FRONTEND_URL"].startswith("https://")
            or not cfg["SUPABASE_URL"].startswith("https://")
            or cfg["SUPABASE_ANON_KEY"] == cfg["SUPABASE_SERVICE_ROLE_KEY"]
            or len(cfg["SECRET_KEY"]) < 32
            or len(cfg["CRON_SECRET"]) < 32
        ):
            raise RuntimeError("Incomplete production configuration")
    admission = Admission()
    web = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    client = httpx.Client(timeout=httpx.Timeout(7, connect=4))
    service = rescue or Rescue(Store(cfg), client, cfg, Interpreter(cfg, client))
    web.state.rescue = service
    store = service.store
    local = cfg.get("APP_ENV") == "development" and not os.getenv("RAILWAY_ENVIRONMENT")
    frontend = cfg.get("FRONTEND_URL", "").rstrip("/")
    web.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend],
        expose_headers=["X-Has-More", "ETag"],
        allow_methods=["GET", "POST"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Message-ID",
            "If-None-Match",
        ],
    )

    @web.exception_handler(Problem)
    async def problem(request, exc):
        return JSONResponse({"error": exc.code}, status_code=exc.status)

    @web.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"error": "invalid_request"}, status_code=422)

    @web.middleware("http")
    async def protect(request, call_next):
        started = monotonic()
        try:
            response = await call_next(request)
        except Exception as exc:
            logging.getLogger("rescue").error("request failed (%s)", type(exc).__name__)
            response = JSONResponse(
                {"error": "temporarily_unavailable"}, status_code=503
            )
        service.monitor.record("http", started, response.status_code < 400)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
            }
        )
        return response

    def dev_access(r):
        return (
            local
            and r.client
            and r.client.host in ("127.0.0.1", "::1")
            and r.url.hostname in ("localhost", "127.0.0.1")
            and "x-forwarded-for" not in r.headers
            and r.headers.get("origin", str(r.base_url).rstrip("/"))
            in (frontend, str(r.base_url).rstrip("/"))
        )

    def operator(r: Request):
        if dev_access(r):
            return
        auth = r.headers.get("authorization", "")
        if not auth.startswith("Bearer ") or not cfg.get("ADMIN_EMAIL"):
            raise Problem(401, "sign_in_required")
        result = client.get(
            cfg["SUPABASE_URL"].rstrip("/") + "/auth/v1/user",
            headers={"apikey": cfg["SUPABASE_ANON_KEY"], "Authorization": auth},
        )
        if (
            not result.is_success
            or result.json().get("is_anonymous")
            or result.json().get("role") != "authenticated"
            or result.json().get("email") != cfg["ADMIN_EMAIL"]
            or not result.json().get("email_confirmed_at")
        ):
            raise Problem(403, "access_denied")

    @web.get("/api/diagnostics", dependencies=[Depends(operator)])
    def diagnostics():
        return service.monitor.snapshot()

    @web.get("/health")
    def health():
        return {"status": "ok"}

    @web.get("/ready")
    def ready():
        store.request("GET", "ndr_cases", {"select": "id", "limit": 0})
        return {
            "status": "ready",
            "gemini_enabled": bool(getattr(service.interpret, "enabled", False)),
        }

    @web.get("/api/config")
    def settings(r: Request):
        return {
            "local": bool(dev_access(r)),
            "sandboxTools": bool(dev_access(r))
            or cfg.get("ENABLE_SANDBOX_TOOLS") == "true",
            "url": cfg["SUPABASE_URL"],
            "anon": cfg["SUPABASE_ANON_KEY"],
        }

    if cfg.get("ENABLE_EVAL_API", "").lower() == "true":

        @web.post("/api/eval/conversations")
        def begin(body: Start, r: Request):
            admission.allow(("start", r.client.host if r.client else ""), 120)
            c = service.start(body.awb, body.tms_api_key, "eval")
            return {"conversation_id": c["id"], "messages": replies(c, 0)[:1]}

        @web.post("/api/eval/conversations/{id}/messages")
        def advance(id: UUID, body: Message):
            if not stop(body.text):
                admission.allow(("eval", id), 60)
            return {"messages": service.message(id, body.text, "eval")}

    @web.post("/api/jobs")
    def jobs(r: Request):
        secret = cfg.get("CRON_SECRET")
        bearer = bool(
            secret
            and hmac.compare_digest(
                r.headers.get("authorization", ""), "Bearer " + secret
            )
        )
        timestamp = r.headers.get("x-rescue-timestamp", "")
        signature = r.headers.get("x-rescue-signature", "")
        signed = False
        if secret and timestamp.isdecimal() and len(timestamp) <= 12 and signature:
            fresh = abs(time() - int(timestamp)) <= 300
            expected = hmac.new(
                secret.encode("utf-8"), timestamp.encode("ascii"), hashlib.sha256
            ).hexdigest()
            signed = fresh and hmac.compare_digest(signature, expected)
        if not secret or not (bearer or signed):
            raise Problem(403, "access_denied")
        return run_jobs(service)

    @web.get("/api/desk", dependencies=[Depends(operator)])
    def queue(response: Response, request: Request, offset: int = 0):
        tenant = service.api(service.pilot).tenant
        offset = max(0, offset)
        # A compressing proxy can weaken the tag. GET uses weak comparison.
        tag = request.headers.get("if-none-match", "").strip().removeprefix("W/")
        if (
            tag
            and isinstance(store, Store)
            and tag == store.queue_version(tenant, offset, 100)
        ):
            return Response(status_code=304, headers={"ETag": tag})
        rows = store.queue(tenant, offset, 100)
        if isinstance(store, Store):
            response.headers["ETag"] = store.page_tag(tenant, offset, rows)
        response.headers["X-Has-More"] = "1" if len(rows) == 100 else "0"
        return [
            {
                k: c[k]
                for k in (
                    "id",
                    "awb",
                    "brand",
                    "reason",
                    "phase",
                    "owner",
                    "created",
                    "attempted",
                    "lang",
                )
            }
            | {
                "latest": c["events"][-1]["at"],
                "customer_count": sum(e["type"] == "customer" for e in c["events"]),
                "customer_preview": next(
                    (e["text"][:160] for e in reversed(c["events"])
                     if e["type"] == "customer" and e.get("text")),
                    None,
                ),
                "preview": next(
                    ({"text": e["text"][:160], "type": e["type"]}
                     for e in reversed(c["events"]) if e.get("text")),
                    None,
                ),
                "resolved": next(
                    (
                        e["at"]
                        for e in c["events"]
                        if e["type"] == "resolution_recorded"
                        and c["phase"] in ("scheduled", "returned")
                    ),
                    None,
                ),
            }
            for c in rows
            if c["scope"] == "pilot"
        ]

    @web.post("/api/desk/open", dependencies=[Depends(operator)])
    def lookup(body: Lookup):
        return {"id": service.start(body.awb, service.pilot, "pilot")["id"]}

    @web.post("/api/desk/sample", dependencies=[Depends(operator)])
    def sample(body: Example):
        if not local and cfg.get("ENABLE_SANDBOX_TOOLS") != "true":
            raise Problem(403, "sandbox_tools_off")
        row = service.api(service.pilot).call(
            "sandbox/ndr",
            body={
                "reason_code": body.reason,
                "language": body.language,
                "customer_name": "Test Customer",
            },
            operation=str(uuid4()),
        )
        return {
            "id": service.start(
                row["awb"], service.pilot, "pilot", generated_ndr=row["ndr_id"]
            )["id"]
        }

    @web.get("/api/desk/{id}", dependencies=[Depends(operator)])
    def detail(id: UUID):
        c = service.get(id, "pilot")
        return (
            public(c, True)
            | {"blocked": store.blocked(c)}
            | {"invite": invite(store, id)}
        )

    @web.post("/api/desk/{id}", dependencies=[Depends(operator)])
    def takeover(id: UUID, body: Control):
        service.desk(id, body.command, body.text)
        return {"ok": True}

    def chat(id: UUID, r: Request):
        check_invite(store, id, r.headers.get("authorization", ""))

    @web.get("/api/chat/{id}", dependencies=[Depends(chat)])
    def transcript(id: UUID):
        c = service.get(id, "pilot")
        return public(c) | {"blocked": store.blocked(c)}

    @lru_cache(maxsize=256)
    def tracking_snapshot(id, revision, minute):
        from .tracking import project

        c = service.get(id, "pilot")
        return project(service.api(c["key"]).shipment(c["awb"]), c["attempted"])

    @web.get("/api/chat/{id}/tracking", dependencies=[Depends(chat)])
    def tracking(id: UUID):
        c = service.get(id, "pilot")
        return tracking_snapshot(id, c["rev"], int(time() // 60))

    @web.post("/api/chat/{id}", dependencies=[Depends(chat)])
    def respond(id: UUID, body: Message, r: Request):
        if not stop(body.text):
            admission.allow(("customer", id), 60)
        token = r.headers.get("x-message-id", "")[:64]
        return {"messages": service.message(id, body.text, "pilot", token)}

    @web.get("/")
    def index():
        return FileResponse(ROOT / "frontend" / "index.html")

    @web.get("/desk")
    def desk_page():
        return FileResponse(ROOT / "frontend" / "desk.html")

    @web.get("/index.html")
    @web.get("/desk.html")
    @web.get("/desk/")
    def canonical_page(request: Request):
        path = "/" if request.url.path == "/index.html" else "/desk"
        query = request.url.query
        return RedirectResponse(path + ("?" + query if query else ""), status_code=308)

    @web.get("/{asset}")
    def assets(
        asset: Literal[
            "style.css",
            "config.js",
            "desk.js",
            "demo.js",
            "login.js",
            "mark.svg",
            "delivery-handoff.svg",
            "inter.woff2",
            "Inter-LICENSE.txt",
        ],
    ):
        if asset == "inter.woff2":
            return FileResponse(ROOT / "frontend" / asset, media_type="font/woff2")
        return FileResponse(ROOT / "frontend" / asset)

    return web
