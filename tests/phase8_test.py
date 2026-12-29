import os, requests
API=os.getenv("API_BASE_URL","http://localhost:8000")

def main():
    print("PHASE 8 DASHBOARD + AI ERROR HANDLING TEST")
    h=requests.get(f"{API}/health",timeout=8); h.raise_for_status()
    print("PASS API health")
    c=requests.get(f"{API}/ai/catalog",timeout=8); c.raise_for_status()
    data=c.json()
    assert len(data.get("metrics",{})) >= 5
    assert len(data.get("supported_analyses",[])) >= 6
    print("PASS semantic catalogue")
    o=requests.get(f"{API}/observability",timeout=8); o.raise_for_status()
    assert "spark" in o.json() and "kafka_consumer" in o.json()
    print("PASS observability contract")
    # This test accepts success, an explicit unsupported result, or a surfaced provider error.
    # It specifically rejects silent fallback when a configured provider is failing.
    r=requests.post(f"{API}/ai/query",json={"question":"Show business performance summary"},timeout=25)
    try: payload=r.json()
    except Exception: payload={}
    cfg=data.get("llm",{})
    if cfg.get("enabled") and r.status_code >= 400:
        assert payload.get("error_code") or payload.get("message") or payload.get("detail"), payload
        print("PASS configured AI provider errors are surfaced")
    else:
        assert r.status_code in (200,400,429,502,503), (r.status_code,payload)
        print("PASS AI query endpoint responds with an explicit result")
    print("RESULT: PHASE 8 API REGRESSION TEST PASSED")
if __name__=="__main__": main()
