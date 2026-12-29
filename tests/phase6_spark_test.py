"""
Phase 6 Spark integration smoke test.
Run from the QuickCommerce-Intelligence-Recoverd project root:
    python tests/phase6_spark_test.py

Creates one real test order through the running API, then waits for a new
Parquet file in the local Spark output directory. It does not reset data,
delete checkpoints, or modify existing test files.
"""
import sys
import time
from pathlib import Path
from datetime import datetime

import requests

API_BASE = "http://localhost:8000"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "data" / "spark" / "output" / "event_window_aggregates"
WAIT_SECONDS = 150
POLL_SECONDS = 5

# Valid synthetic IDs read from the user's existing PostgreSQL database.
CUSTOMER_ID = "a4e9822e-856b-537f-a90f-2c30c0e97395"
STORE_ID = "4f828ded-0aff-52fc-9223-3e69e5aab0fe"


def parquet_snapshot():
    if not OUTPUT_DIR.exists():
        return {}
    return {
        str(file.resolve()): (file.stat().st_size, file.stat().st_mtime_ns)
        for file in OUTPUT_DIR.rglob("*.parquet")
        if file.is_file()
    }


def main():
    print("PHASE 6 SPARK INTEGRATION TEST")
    print(f"API: {API_BASE}")
    print(f"Expected Spark output: {OUTPUT_DIR}")

    try:
        health = requests.get(f"{API_BASE}/health", timeout=10)
        health.raise_for_status()
        print("PASS API health")
    except Exception as exc:
        print(f"FAIL API health: {exc}")
        return 1

    before = parquet_snapshot()
    payload = {
        "customer_id": CUSTOMER_ID,
        "store_id": STORE_ID,
        "total_amount": 427.50,
        "order_status": "PLACED",
    }

    try:
        response = requests.post(f"{API_BASE}/orders", json=payload, timeout=20)
        response.raise_for_status()
        order = response.json()
        print("PASS order created through API")
        print(f"API response: {order}")
    except Exception as exc:
        print(f"FAIL order creation: {exc}")
        if getattr(exc, "response", None) is not None:
            print(exc.response.text)
        return 1

    print(f"Waiting up to {WAIT_SECONDS}s for a new/updated Parquet file...")
    deadline = time.time() + WAIT_SECONDS
    while time.time() < deadline:
        time.sleep(POLL_SECONDS)
        after = parquet_snapshot()
        changed = [
            path for path, signature in after.items()
            if path not in before or before[path] != signature
        ]
        if changed:
            print("PASS Spark wrote/updated Parquet output:")
            for path in changed:
                print(f"  {path}")
            print("RESULT: PHASE 6 SPARK INTEGRATION TEST PASSED")
            return 0

    print("INCONCLUSIVE: API accepted the order, but no new/updated Parquet file")
    print("was detected within the wait period.")
    print("Check Spark logs and confirm the Spark output directory is mounted.")
    print(f"Existing Parquet files before test: {len(before)}")
    print("RESULT: SPARK OUTPUT NOT VERIFIED")
    return 2


if __name__ == "__main__":
    sys.exit(main())
