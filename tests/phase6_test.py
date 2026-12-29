import requests
BASE="http://localhost:8000"
def main():
    print("PHASE 6 OBSERVABILITY API TEST")
    for path in ("/health","/observability","/lineage/details"):
        r=requests.get(BASE+path,timeout=10); r.raise_for_status()
        print(f"PASS {path}: HTTP {r.status_code}")
    payload=requests.get(BASE+"/observability",timeout=10).json()
    required={"services","database","spark","kafka_consumer","data_quality","lineage"}
    missing=required-set(payload)
    if missing: raise SystemExit(f"FAIL missing fields: {sorted(missing)}")
    print("PASS observability payload structure")
    print("Spark:",payload["spark"].get("status"))
    print("Consumer lag:",payload["kafka_consumer"].get("status"))
    print("Warehouse models:",payload["database"].get("warehouse_models_present"))
    print("RESULT: PHASE 6 API SMOKE TEST PASSED")
    print("Unavailable/not-yet-run statuses are diagnostics, not test failures.")
if __name__=="__main__": main()
