import os
import requests
API = os.getenv("API_BASE_URL", "http://localhost:8000")

def main():
    print("PHASE 7B LLM-ASSISTED ANALYTICS TEST")
    catalog = requests.get(f"{API}/ai/catalog", timeout=8)
    catalog.raise_for_status()
    cfg = catalog.json().get("llm", {})
    print(f"PASS LLM configuration exposed: enabled={cfg.get('enabled')}")
    print(f"Routing mode: {cfg.get('mode')}")
    # These phrases are intentionally supported by both the LLM and deterministic fallback.
    cases = [
        ("Which stores have the highest GMV?", "top_stores"),
        ("Show daily GMV trend", "daily_gmv"),
        ("Show sales by product category", "category_sales"),
        ("Show orders by status", "order_status"),
        ("Compare average delivery time by store", "delivery_time"),
        ("Show business performance summary", "summary"),
    ]
    for question, expected in cases:
        response = requests.post(f"{API}/ai/query", json={"question": question}, timeout=15)
        response.raise_for_status()
        data = response.json()
        assert data.get("status") == "success", data
        assert data.get("intent") == expected, data
        gov = data.get("governance", {})
        assert gov.get("read_only") is True and gov.get("user_sql_executed") is False, data
        print(f"PASS {expected}: {data.get('row_count')} rows; route={data.get('interpretation', {}).get('mode')}")
    print("RESULT: PHASE 7B GOVERNED ROUTING TEST PASSED")
    print("Live LLM classification requires OPENAI_API_KEY; otherwise safe deterministic routing is used.")

if __name__ == "__main__":
    main()
