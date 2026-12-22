"""Explicit runner for a local pilot. Importing this module starts no jobs."""

import argparse
import time

from .feed import scan


def run_jobs(service):
    started = time.monotonic()
    ok = False
    try:
        service.tick()
        count = scan(service)
        ok = True
        return {"started": count}
    finally:
        service.monitor.record("jobs", started, ok)


def run_loop(service, interval=60, once=False):
    while True:
        try:
            result = run_jobs(service)
            print("Jobs completed, new cases", result["started"], flush=True)
        except Exception as exc:
            print("Job cycle failed", type(exc).__name__, flush=True)
            if once:
                return 1
        if once:
            return 0
        time.sleep(interval)


def main():
    from .main import create_app

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    service = create_app().state.rescue
    if service.config.get("APP_ENV") != "development":
        parser.error("This local runner requires APP_ENV=development")
    return run_loop(service, once=args.once)


if __name__ == "__main__":
    raise SystemExit(main())
