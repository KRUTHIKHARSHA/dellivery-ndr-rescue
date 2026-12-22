"""Short-lived chat capabilities and bounded local admission control."""

import hmac
import re
import time
from collections import OrderedDict, deque
from threading import Lock

from .store import Problem

# The link stays stable across desk refreshes within a 5-minute bucket.
BUCKET = 300
LIFETIME = 86400


def invite(store, case_id):
    issued = int(time.time()) // BUCKET * BUCKET
    return str(issued) + "." + store.digest("chat-v2", str(case_id), issued)


def check_invite(store, case_id, auth):
    match = re.fullmatch(r"Bearer ([0-9]{1,12})\.([a-f0-9]{64})", auth)
    if match:
        issued = int(match[1])
        if 0 <= time.time() - issued < LIFETIME and hmac.compare_digest(
            store.digest("chat-v2", str(case_id), issued), match[2]
        ):
            return
    raise Problem(403, "invalid_invite")


class Admission:
    """Supplement the shared TMS quota with per-process request limits."""

    def __init__(self):
        self.lock = Lock()
        self.windows = OrderedDict()

    def allow(self, key, limit):
        with self.lock:
            now = time.monotonic()
            if key not in self.windows and len(self.windows) >= 4096:
                self.windows.popitem(last=False)
            window = self.windows.setdefault(key, deque())
            self.windows.move_to_end(key)
            while window and window[0] <= now - 60:
                window.popleft()
            if len(window) >= limit:
                raise Problem(429, "quota_busy")
            window.append(now)
