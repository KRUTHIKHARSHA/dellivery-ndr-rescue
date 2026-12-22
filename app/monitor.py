"""Bounded, process-local diagnostics. Never record payloads, URLs or IDs."""

from collections import Counter, deque
from threading import Lock
from time import monotonic

from .store import now


class Monitor:
    def __init__(self):
        self.lock = Lock()
        self.counts = Counter()
        self.samples = {k: deque(maxlen=256) for k in ("http", "model", "jobs")}
        self.last_job = None

    def count(self, name):
        with self.lock:
            self.counts[name] += 1

    def record(self, channel, started, success, usage=None):
        with self.lock:
            self.samples[channel].append(round((monotonic() - started) * 1000, 1))
            self.counts[channel + ("_ok" if success else "_failed")] += 1
            if channel == "jobs":
                self.last_job = {"finished": now().isoformat(), "success": success}
            if channel == "model":
                for field in (
                    "promptTokenCount",
                    "candidatesTokenCount",
                    "totalTokenCount",
                ):
                    value = usage.get(field) if isinstance(usage, dict) else None
                    if type(value) is int and value >= 0:
                        self.counts[field] += value

    def snapshot(self):
        with self.lock:
            latency = {}
            for name, samples in self.samples.items():
                if samples:
                    ordered = sorted(samples)
                    latency[name] = {
                        "samples": len(ordered),
                        "p95_ms": ordered[(95 * len(ordered) - 1) // 100],
                    }
            return {
                "counts": dict(self.counts),
                "latency": latency,
                "last_job": self.last_job,
            }
