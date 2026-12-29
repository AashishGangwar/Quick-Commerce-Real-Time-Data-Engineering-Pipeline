"""Optional OpenAI intent classification. The model never generates SQL."""
from __future__ import annotations
import json, os, re
from typing import Any
import requests

DEFAULT_BASE_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4o-mini"

def llm_configuration() -> dict[str, Any]:
    enabled = bool(os.getenv("OPENAI_API_KEY", "").strip())
    return {
        "enabled": enabled,
        "provider": "OpenAI-compatible Chat Completions",
        "model": os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
        "mode": "llm_intent_classification" if enabled else "deterministic_fallback",
        "note": ("Live LLM intent classification is enabled. SQL remains server-owned."
                 if enabled else "No OPENAI_API_KEY configured. Approved deterministic routing is active.")
    }

def _parse_json(content: str) -> dict[str, Any]:
    value = json.loads(content.strip())
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value

def classify_question(question: str, approved_intents: list[str]) -> dict[str, Any]:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        return {"intent": None, "mode": "deterministic_fallback", "model": None,
                "reason": "No API key configured"}
    model = os.getenv("OPENAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    url = os.getenv("OPENAI_BASE_URL", DEFAULT_BASE_URL).strip()
    prompt = {
        "question": question, "allowed_intent_ids": sorted(set(approved_intents)),
        "analyses": [
            {"id": "summary", "meaning": "Overall GMV, orders, AOV and delivery time"},
            {"id": "top_stores", "meaning": "Rank stores by GMV or revenue"},
            {"id": "daily_gmv", "meaning": "Daily GMV or sales trend"},
            {"id": "category_sales", "meaning": "Sales by product category"},
            {"id": "order_status", "meaning": "Orders grouped by status"},
            {"id": "delivery_time", "meaning": "Delivery duration by store"},
        ]}
    try:
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model, "temperature": 0,
                  "response_format": {"type": "json_object"},
                  "messages": [
                      {"role": "system", "content":
                       "Classify the question. Return only JSON with keys intent and reason. "
                       "intent must be one allowed ID or 'unsupported'. Never return SQL or code."},
                      {"role": "user", "content": json.dumps(prompt)}]},
            timeout=(4, 12))
        if response.status_code >= 400:
            try:
                body = response.json().get("error", {})
                message = body.get("message") or response.text
                code = body.get("code") or body.get("type") or f"http_{response.status_code}"
            except Exception:
                message, code = response.text, f"http_{response.status_code}"
            return {"error": True, "status_code": response.status_code,
                    "error_code": str(code), "message": str(message)[:700],
                    "mode": "llm_error", "model": model}
        content = response.json()["choices"][0]["message"]["content"]
        result = _parse_json(content)
        intent = result.get("intent")
        allowed = sorted(set(approved_intents))
        if intent not in allowed and intent != "unsupported":
            return {"error": True, "status_code": 502, "error_code": "invalid_llm_intent",
                    "message": "The AI returned an intent outside the approved analysis catalogue.",
                    "mode": "llm_error", "model": model}
        return {"intent": None if intent == "unsupported" else intent,
                "unsupported": intent == "unsupported",
                "mode": "llm_intent_classification", "model": model,
                "reason": str(result.get("reason", ""))[:240]}
    except requests.RequestException as exc:
        return {"error": True, "status_code": 502, "error_code": "llm_connection_error",
                "message": f"Could not reach the configured AI provider: {type(exc).__name__}.",
                "mode": "llm_error", "model": model}
    except Exception as exc:
        return {"error": True, "status_code": 502, "error_code": "llm_response_error",
                "message": f"The AI provider returned an unreadable response: {type(exc).__name__}.",
                "mode": "llm_error", "model": model}
