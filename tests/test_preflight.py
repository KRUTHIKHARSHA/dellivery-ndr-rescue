"""Local HTTP, recovery, privacy and policy checks with synthetic data only."""

import hashlib
import hmac
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.access import LIFETIME
from app.interpret import MODEL, Interpreter
from app.jobs import run_jobs, run_loop
from app.main import create_app
from app.service import Rescue
from app.store import Problem, Store
from tests.support import Memory, Sandbox, fixture


class ScanStore(Memory):
    def __init__(self, start):
        super().__init__()
        self.cursor = {
            "page": 1,
            "started_at": start.isoformat(),
            "next_run": start.isoformat(),
        }

    def request(self, method, table, params, data=None):
        assert table == "ndr_scans"
        with self.lock:
            if method == "PATCH":
                if params["next_run"] != "eq." + self.cursor["next_run"]:
                    return []
                self.cursor.update(data)
            return [self.cursor.copy()]


class JobsTest(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 21, 7, tzinfo=UTC)
        self.store = ScanStore(self.start)
        self.api = Sandbox({"reason_code": "ADDRESS_ISSUE"})
        self.api.page = Mock(
            return_value={
                "data": [
                    {
                        "attempted_at": (self.start - timedelta(days=2)).isoformat(),
                        "ndr_id": "old",
                        "awb": "OLD",
                    },
                    dict(self.api.ndr("TEST"), awb="TEST"),
                ],
                "next_page": None,
            }
        )
        self.clock = Mock(return_value=self.start)
        for path in ["app.feed.now", "app.service.now"]:
            p = patch(path, self.clock)
            p.start()
            self.addCleanup(p.stop)

    def restart(self):
        service = Rescue(self.store, None, {"TMS_API_KEY": "offline"})
        service.api = lambda key: self.api
        return service

    def test_loop_reminder_then_escalate_across_restart(self):
        service = self.restart()

        def advance(interval):
            self.clock.return_value += timedelta(seconds=interval)
            if self.clock.return_value >= self.start + timedelta(minutes=31):
                raise KeyboardInterrupt

        with (
            patch("app.jobs.time.sleep", advance),
            patch("builtins.print"),
            self.assertRaises(KeyboardInterrupt),
        ):
            run_loop(service)
        self.assertEqual(len(self.store.cases), 1)
        self.assertEqual(service.monitor.snapshot()["counts"]["jobs_ok"], 31)
        self.clock.return_value = self.start + timedelta(minutes=61)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(run_jobs, [self.restart() for _ in range(4)]))
        case = self.store.read(awb="TEST")
        self.assertEqual(case["owner"], "desk")
        self.assertIsNone(case["due_at"])
        self.assertEqual(
            [x["type"] for x in case["events"]],
            ["ndr_received", "agent", "reminder", "agent", "handoff"],
        )

    def test_auth_interruption_and_retry_after_lease(self):
        service = self.restart()
        self.api.page.side_effect = Problem()
        with TestClient(create_app({"CRON_SECRET": "fixture"}, service)) as web:
            self.assertEqual(web.post("/api/jobs").status_code, 403)
            headers = {"Authorization": "Bearer fixture"}
            self.assertEqual(web.post("/api/jobs", headers=headers).status_code, 503)
            self.assertFalse(service.monitor.snapshot()["last_job"]["success"])
            self.api.page.side_effect = None
            self.assertEqual(
                web.post("/api/jobs", headers=headers).json(), {"started": 0}
            )
            self.clock.return_value += timedelta(seconds=91)
            self.assertEqual(
                web.post("/api/jobs", headers=headers).json(), {"started": 1}
            )
        self.assertEqual(service.monitor.snapshot()["counts"]["jobs_failed"], 1)

    def test_signed_cron_authentication_and_expiry(self):
        service = self.restart()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            b"fixture", timestamp.encode("ascii"), hashlib.sha256
        ).hexdigest()
        with TestClient(create_app({"CRON_SECRET": "fixture"}, service)) as web:
            headers = {
                "X-Rescue-Timestamp": timestamp,
                "X-Rescue-Signature": signature,
            }
            valid = web.post("/api/jobs", headers=headers)
            self.assertEqual(valid.status_code, 200)
            self.assertIn("started", valid.json())
            expired_timestamp = str(int(time.time()) - 301)
            expired_signature = hmac.new(
                b"fixture", expired_timestamp.encode("ascii"), hashlib.sha256
            ).hexdigest()
            expired = {
                "X-Rescue-Timestamp": expired_timestamp,
                "X-Rescue-Signature": expired_signature,
            }
            self.assertEqual(web.post("/api/jobs", headers=expired).status_code, 403)

    def test_uncertain_becomes_verified_without_second_post(self):
        service = self.restart()
        cid = service.start("TEST", "offline", "pilot")["id"]
        self.api.post = Mock(side_effect=Problem())
        service.message(cid, "tomorrow evening", "pilot")
        service.message(cid, "yes", "pilot")
        self.assertEqual(service.get(cid)["phase"], "uncertain")
        self.api.remote.update(
            status="REATTEMPT_SCHEDULED", next_attempt=service.get(cid)["draft"]
        )
        self.clock.return_value += timedelta(seconds=91)
        run_jobs(self.restart())
        self.assertEqual(service.get(cid)["phase"], "scheduled")
        self.assertEqual(self.api.post.call_count, 1)


class WebTest(unittest.TestCase):
    def setUp(self):
        self.service, self.api, self.cid = fixture()
        self.cfg = {
            "ADMIN_EMAIL": "desk@example.test",
            "SUPABASE_URL": "https://example.test",
            "SUPABASE_ANON_KEY": "anon",
            "ENABLE_EVAL_API": "true",
        }
        self.web = TestClient(create_app(self.cfg, self.service))
        self.web.__enter__()
        self.addCleanup(self.web.__exit__, None, None, None)
        self.user = {
            "email": self.cfg["ADMIN_EMAIL"],
            "email_confirmed_at": "today",
            "role": "authenticated",
        }
        self.auth = {"Authorization": "Bearer stub"}

    def test_hosted_sign_in_illustration(self):
        self.assertIn('src="./delivery-handoff.svg"', self.web.get("/").text)
        image = self.web.get("/delivery-handoff.svg")
        self.assertEqual(image.status_code, 200)
        self.assertIn("image/svg+xml", image.headers["content-type"])

    def operator(self, path, **overrides):
        with patch.object(
            httpx.Client,
            "get",
            return_value=httpx.Response(200, json=self.user | overrides),
        ):
            return self.web.request("GET", path, headers=self.auth)

    def test_role_and_metrics(self):
        path = "/api/diagnostics"
        self.assertEqual(self.web.get(path).status_code, 401)
        for overrides in (
            {"email": "different@example.test"},
            {"email_confirmed_at": None},
            {"role": "anon"},
            {"is_anonymous": True},
        ):
            self.assertEqual(self.operator(path, **overrides).status_code, 403)
        self.service.message(self.cid, "return it", "pilot")
        self.service.message(self.cid, "yes", "pilot")
        result = self.operator(path)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["counts"]["rto_verified"], 1)
        for private in (
            "return it",
            self.cid,
            "offline",
            "TEST",
            self.cfg["ADMIN_EMAIL"],
        ):
            self.assertNotIn(private, result.text)

    def test_link_expiry_and_scope(self):
        desk = "/api/desk/" + self.cid
        path = "/api/chat/" + self.cid
        with patch("app.access.time.time", return_value=1800000000) as clock:
            token = self.operator(desk).json()["invite"]
            headers = {"Authorization": "Bearer " + token}
            clock.return_value += 120
            self.assertEqual(token, self.operator(desk).json()["invite"])
            result = self.web.get(path, headers=headers)
            self.assertEqual(result.status_code, 200)
            self.assertNotIn("invite", result.json())
            self.assertEqual(
                self.web.get("/api/chat/" + str(uuid4()), headers=headers).status_code,
                403,
            )
            self.assertEqual(
                self.web.get(
                    path, headers={"Authorization": "Bearer " + token + "0"}
                ).status_code,
                403,
            )
            clock.return_value = 1800000000 + LIFETIME
            self.assertEqual(self.web.get(path, headers=headers).status_code, 403)
            self.assertEqual(
                self.web.post(
                    path, headers=headers, json={"text": "cancel"}
                ).status_code,
                403,
            )
            self.assertNotEqual(token, self.operator(desk).json()["invite"])

    @patch("app.service.now", new=lambda: datetime(2026, 12, 21, 6, tzinfo=UTC))
    def test_eval_http_race_and_limits(self):
        start = "/api/eval/conversations"
        body = {"awb": "TEST", "tms_api_key": "synthetic-key"}
        data = self.web.post(start, json=body).json()
        self.assertEqual(set(data), {"conversation_id", "messages"})
        self.assertEqual(set(data["messages"][0]), {"text"})
        cid = data["conversation_id"]
        path = start + "/" + cid + "/messages"
        self.assertEqual(self.operator("/api/desk/" + cid).status_code, 404)

        def send(text):
            return self.web.post(path, json={"text": text})

        self.assertEqual(send("tomorrow morning").status_code, 200)
        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(send, ["yes"] * 24))
        self.assertTrue(
            all(
                r.status_code == 200 and set(r.json()) == {"messages"}
                for r in responses
            )
        )
        self.assertEqual(len(self.api.writes), 1)
        for _ in range(35):
            self.assertEqual(send("yes").status_code, 200)
        self.assertEqual(send("hi").status_code, 429)
        self.assertEqual(send("STOP").json(), {"messages": []})
        self.assertEqual(self.api.writes[-1]["kind"], "opt-out")

    def test_start_quota_and_safe_errors(self):
        with patch.object(
            self.service, "start", side_effect=Problem(404, "no_unique_open_ndr")
        ) as start:
            for i in range(121):
                r = self.web.post(
                    "/api/eval/conversations",
                    json={"awb": "TEST", "tms_api_key": "canary"},
                )
                self.assertEqual(r.status_code, 404 if i < 120 else 429)
                self.assertNotIn("canary", r.text)
            self.assertEqual(start.call_count, 120)

    def test_queue_revalidates_before_decrypting(self):
        store = Store.__new__(Store)
        store.secret = b"fixture"
        first = self.service.get(self.cid)
        rows = [dict(first, scope="eval", id=str(uuid4())) for _ in range(99)] + [first]
        store.queue = Mock(return_value=rows)
        store.request = Mock(return_value=rows)
        self.service.store = store
        with (
            TestClient(create_app(self.cfg, self.service)) as web,
            patch.object(
                httpx.Client, "get", return_value=httpx.Response(200, json=self.user)
            ),
        ):
            path = "/api/desk?offset=0"
            page = web.request("GET", path, headers=self.auth)
            self.assertEqual(len(page.json()), 1)
            self.assertEqual(page.headers["X-Has-More"], "1")
            headers = dict(self.auth, **{"If-None-Match": page.headers["ETag"]})
            self.assertEqual(web.request("GET", path, headers=headers).status_code, 304)
            headers["If-None-Match"] = "W/" + page.headers["ETag"]
            self.assertEqual(web.request("GET", path, headers=headers).status_code, 304)
            self.assertEqual(store.request.call_args.args[2]["select"], "id,rev")
            store.queue.assert_called_once()
            first["rev"] += 1
            changed = web.request("GET", path, headers=headers)
            self.assertEqual(changed.status_code, 200)
            self.assertNotEqual(changed.headers["ETag"], page.headers["ETag"])

    def test_production_config(self):
        with self.assertRaisesRegex(RuntimeError, "Incomplete production"):
            create_app({"APP_ENV": "production"})


class PolicyTest(unittest.TestCase):
    def test_incomplete_pin_correction_cannot_reuse_previous_value(self):
        service, api, cid = fixture()
        for turn in ("address 42 Elm, near arch, 600001", "pincode 123", "yes"):
            service.message(cid, turn, "pilot")
        self.assertFalse(api.writes)
        draft = service.get(cid)["draft"]
        self.assertNotIn("pincode", draft)
        self.assertIn("42 Elm", draft["line1"])
        service.message(cid, "600002", "pilot")
        service.message(cid, "yes", "pilot")
        self.assertEqual(api.writes[0]["body"]["pincode"], "600002")

    def test_brands(self):
        for brand, language, request in [
            (" Paper  Moon ", "en", "pay online"),
            ("Cedar Studio", "ta", "tomorrow morning"),
            ("Cedar Studio", "en", "cancel"),
        ]:
            service, api, cid = fixture(
                {"brand": brand, "language": language, "reason_code": "COD_NOT_READY"}
            )
            if language == "ta":
                self.assertEqual(service.get(cid)["owner"], "desk")
            if "Moon" in brand:
                self.assertTrue(
                    service.get(cid)["events"][-1]["text"].startswith("Hello!")
                )
            for text in [request, "yes"]:
                service.message(cid, text, "pilot")
            self.assertFalse(api.writes)
            self.assertEqual(service.get(cid)["owner"], "desk")
            service.message(cid, "STOP", "pilot")
            self.assertEqual(api.writes[-1]["kind"], "opt-out")

    def test_model_fallback_and_aggregate_usage(self):
        client = Mock()
        model = Interpreter(
            {
                "GEMINI_MODEL": MODEL,
                "GEMINI_API_KEY": "fake",
                "GEMINI_FREE_TIER_CONFIRMED": "true",
            },
            client,
        )
        client.post.side_effect = [
            httpx.ReadTimeout("private"),
            httpx.Response(200, json={"candidates": []}),
            httpx.Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": '{"intent":"rto"}'}]}}
                    ]
                },
            ),
            httpx.Response(
                200,
                json={
                    "usageMetadata": {"totalTokenCount": 17},
                    "candidates": [
                        {"content": {"parts": [{"text": '{"intent":"address"}'}]}}
                    ],
                },
            ),
        ]
        self.assertEqual(
            [model("delivery later") for _ in range(5)],
            [None, None, None, "address", None],
        )
        self.assertEqual(
            model.monitor.snapshot()["counts"],
            {
                "model_failed": 3,
                "model_ok": 1,
                "model_throttled": 1,
                "totalTokenCount": 17,
            },
        )
