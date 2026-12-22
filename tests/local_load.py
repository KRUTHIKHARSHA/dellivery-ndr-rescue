"""Small loopback HTTP load check. No database, external TMS or model calls."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from socket import socket
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch

import httpx
import uvicorn

from app.main import create_app
from tests.support import fixture


@patch("app.service.now", new=lambda: datetime(2026, 12, 21, 6, tzinfo=UTC))
def run():
    service, api, _ = fixture()
    app = create_app({"ENABLE_EVAL_API": "true"}, service)
    server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error"))
    with socket() as sock:
        sock.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                sleep(0.05)
            assert server.started
            with httpx.Client(
                base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", trust_env=False
            ) as client:
                start = "/api/eval/conversations"
                response = client.post(
                    start, json={"awb": "TEST", "tms_api_key": "fixture"}
                )
                cid = response.json()["conversation_id"]
                path = start + "/" + cid + "/messages"
                response = client.post(path, json={"text": "tomorrow morning"})
                assert response.is_success and service.get(cid)["phase"] == "confirm"

                def hit(n):
                    before = monotonic()
                    result = (
                        client.post(path, json={"text": "yes"})
                        if n % 4 == 0
                        else client.get("/health")
                    )
                    assert result.status_code == 200
                    return (monotonic() - before) * 1000

                with ThreadPoolExecutor(12) as pool:
                    samples = sorted(pool.map(hit, range(160)))
                assert len(api.writes) == 1 and service.get(cid)["phase"] == "scheduled"
                print(
                    "Loopback 12 threads, 120 health reads and 40 repeated confirmations, one write"
                )
                print(
                    "Median ms", round(samples[79], 1), "p95 ms", round(samples[151], 1)
                )
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    run()
