"""Phase 7 API smoke test. Run after rebuilding the API and dashboard."""
import requests

BASE = "http://localhost:8000"

def main():
    print("PHASE 7 GOVERNED AI ANALYTICS TEST")
    health = requests.get(f"{BASE}/health", timeout=10)
    health.raise_for_status()
    print("PASS API health")

    catalog = requests.get(f"{BASE}/ai/catalog", timeout=10)
    catalog.raise_for_status()
    body = catalog.json()
    assert "metrics" in body and "supported_analyses" in body
    assert body["execution_policy"]["read_only"] is True
    assert body["execution_policy"]["external_llm"] is False
    print(f"PASS semantic catalogue: {len(body['metrics'])} metrics, {len(body['supported_analyses'])} analyses")

    checks = [
        ("Which stores have the highest GMV?", "top_stores"),
        ("Show daily GMV trend", "daily_gmv"),
        ("Show sales by product category", "category_sales"),
        ("Show orders by status", "order_status"),
        ("Compare average delivery time by store", "delivery_time"),
        ("Show business performance summary", "summary"),
    ]
    for question, expected in checks:
        response = requests.post(f"{BASE}/ai/query", json={"question": question}, timeout=12)
        response.raise_for_status()
        result = response.json()
        assert result["status"] == "success", result
        assert result["intent"] == expected, result
        assert result["governance"]["read_only"] is True
        assert result["governance"]["user_sql_executed"] is False
        print(f"PASS {expected}: {result['row_count']} rows")

    unsupported = requests.post(
        f"{BASE}/ai/query",
        json={"question": "Tell me a joke about delivery drivers"},
        timeout=10,
    )
    unsupported.raise_for_status()
    assert unsupported.json()["status"] == "unsupported"
    print("PASS unsupported questions are safely rejected")
    print("RESULT: PHASE 7 GOVERNED ANALYTICS API TEST PASSED")

if __name__ == "__main__":
    main()
