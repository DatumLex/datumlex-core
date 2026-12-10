"""Run a bounded, read-only API health check and write sanitized evidence."""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from deploy_render import smoke

API_HEALTH = "https://datumlex-demo-api.onrender.com/api/health/"
REPORT_PATH = Path(__file__).resolve().parents[2] / "output" / "cd" / "api-health.json"


def observe(attempts=3, delay=10, check=smoke, sleep=time.sleep):
    if not 1 <= attempts <= 3:
        raise ValueError("Health monitoring allows one to three attempts")
    started = time.monotonic()
    result = {"observed_at": datetime.now(timezone.utc).isoformat(), "status": "FAILED"}
    for attempt in range(1, attempts + 1):
        result["attempts"] = attempt
        try:
            check(API_HEALTH, expected_json=True)
            result["status"] = "HEALTHY"
            break
        except (OSError, ValueError) as error:
            result["last_failure_type"] = type(error).__name__
            if attempt < attempts:
                sleep(delay)
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    result = observe()
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["status"])
    return 0 if result["status"] == "HEALTHY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
