"""
Governed natural-language analytics for QuickCommerce Intelligence.

Deterministic intent routing to reviewed SQL templates. No user-authored SQL
is accepted or executed.
"""
from __future__ import annotations

import re
from typing import Any

from app.db import get_conn
from app.llm_router import classify_question, llm_configuration

CATALOG = {
    "gmv": {"label": "GMV", "definition": "Sum of total_amount for delivered orders in the selected period.", "source": "analytics.fct_orders", "rule": "SUM(delivered_gmv)"},
    "orders": {"label": "Orders", "definition": "Count of orders in the selected period.", "source": "analytics.fct_orders", "rule": "COUNT(*)"},
    "aov": {"label": "Average order value", "definition": "Average total_amount across orders in the selected period.", "source": "analytics.fct_orders", "rule": "AVG(total_amount)"},
    "delivery_time": {"label": "Average delivery time", "definition": "Average delivery_minutes for delivered orders with a recorded duration.", "source": "analytics.fct_orders", "rule": "AVG(delivery_minutes) FILTER (WHERE order_status = 'DELIVERED')"},
    "category_sales": {"label": "Category sales", "definition": "Gross item sales from delivered order items, grouped by product category.", "source": "analytics.mart_product_category", "rule": "SUM(gross_item_sales)"},
}

QUERIES = {
    "summary": {
        "title": "Business performance summary",
        "description": "GMV, order count, average order value and average delivery time.",
        "sql": """
            SELECT COALESCE(SUM(delivered_gmv), 0)::numeric(14,2) AS gmv,
                   COUNT(*)::bigint AS orders,
                   COALESCE(AVG(total_amount), 0)::numeric(14,2) AS aov,
                   AVG(delivery_minutes) FILTER (
                       WHERE order_status = 'DELIVERED' AND delivery_minutes IS NOT NULL
                   )::numeric(10,2) AS avg_delivery_minutes
            FROM analytics.fct_orders
            WHERE order_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
        """,
        "columns": ["gmv", "orders", "aov", "avg_delivery_minutes"], "params": (30,),
    },
    "top_stores": {
        "title": "Top stores by GMV",
        "description": "Ranks stores by delivered GMV over the last 30 days.",
        "sql": """
            SELECT s.store_name, s.store_city, SUM(f.delivered_gmv)::numeric(14,2) AS gmv,
                   COUNT(*)::bigint AS orders
            FROM analytics.fct_orders f
            JOIN analytics.dim_stores s ON s.store_id = f.store_id
            WHERE f.order_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
            GROUP BY s.store_id, s.store_name, s.store_city
            ORDER BY gmv DESC
            LIMIT 10
        """,
        "columns": ["store_name", "store_city", "gmv", "orders"], "params": (30,),
    },
    "daily_gmv": {
        "title": "Daily GMV trend",
        "description": "Daily delivered GMV for the last 30 days.",
        "sql": """
            SELECT order_date, SUM(delivered_gmv)::numeric(14,2) AS gmv,
                   COUNT(*)::bigint AS orders
            FROM analytics.fct_orders
            WHERE order_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
            GROUP BY order_date ORDER BY order_date LIMIT 31
        """,
        "columns": ["order_date", "gmv", "orders"], "params": (30,),
    },
    "category_sales": {
        "title": "Sales by product category",
        "description": "Delivered item sales grouped by category over the last 30 days.",
        "sql": """
            SELECT category, SUM(gross_item_sales)::numeric(14,2) AS gross_item_sales,
                   SUM(units_sold)::bigint AS units_sold,
                   SUM(orders_count)::bigint AS category_order_counts
            FROM analytics.mart_product_category
            WHERE order_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
            GROUP BY category ORDER BY gross_item_sales DESC LIMIT 20
        """,
        "columns": ["category", "gross_item_sales", "units_sold", "category_order_counts"], "params": (30,),
    },
    "order_status": {
        "title": "Orders by status",
        "description": "Order counts grouped by current order status over the last 30 days.",
        "sql": """
            SELECT order_status, COUNT(*)::bigint AS orders
            FROM analytics.fct_orders
            WHERE order_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
            GROUP BY order_status ORDER BY orders DESC LIMIT 20
        """,
        "columns": ["order_status", "orders"], "params": (30,),
    },
    "delivery_time": {
        "title": "Average delivery time by store",
        "description": "Average recorded delivery duration for delivered orders by store over the last 30 days.",
        "sql": """
            SELECT s.store_name, s.store_city,
                   AVG(f.delivery_minutes)::numeric(10,2) AS avg_delivery_minutes,
                   COUNT(*)::bigint AS delivered_orders
            FROM analytics.fct_orders f
            JOIN analytics.dim_stores s ON s.store_id = f.store_id
            WHERE f.order_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
              AND f.order_status = 'DELIVERED' AND f.delivery_minutes IS NOT NULL
            GROUP BY s.store_id, s.store_name, s.store_city
            ORDER BY avg_delivery_minutes ASC LIMIT 20
        """,
        "columns": ["store_name", "store_city", "avg_delivery_minutes", "delivered_orders"], "params": (30,),
    },
}

def _intent(question: str) -> str | None:
    q = re.sub(r"\s+", " ", question.lower()).strip()
    if not q:
        return None

    # Match the more specific store-ranking request before the generic GMV rule.
    store_phrases = (
        "which stores", "what stores", "top store", "top stores",
        "best store", "best stores", "store ranking", "highest gmv store",
        "highest gmv stores", "stores by gmv", "rank stores",
        "rank the stores", "store with the highest gmv",
    )
    if any(x in q for x in store_phrases) and any(
        x in q for x in ("gmv", "revenue", "sales", "top", "best", "highest", "rank")
    ):
        return "top_stores"
    if any(x in q for x in ("daily gmv", "gmv trend", "sales trend", "daily sales", "trend over time")):
        return "daily_gmv"
    if any(x in q for x in ("category", "categories", "product sales", "category sales", "sales by product")):
        return "category_sales"
    if any(x in q for x in ("order status", "orders by status", "status breakdown", "cancellation", "cancelled orders")):
        return "order_status"
    if any(x in q for x in ("delivery time", "delivery duration", "fastest delivery", "slowest delivery")):
        return "delivery_time"
    if any(x in q for x in ("summary", "overall", "how is business", "business performance", "gmv", "revenue", "aov", "average order value", "how many orders", "total orders")):
        return "summary"
    return None

def _execute(spec: dict[str, Any]) -> list[dict[str, Any]]:
    with get_conn() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '5000ms'")
        rows = conn.execute(spec["sql"], spec["params"]).fetchall()
        names = spec["columns"]
        return [
            {name: (value.isoformat() if hasattr(value, "isoformat") else float(value) if hasattr(value, "as_tuple") else value)
             for name, value in zip(names, row)}
            for row in rows
        ]

def answer_question(question: str) -> dict[str, Any]:
    if len(question) > 500:
        return {"status": "rejected", "message": "Please keep the question under 500 characters."}
    llm_result = classify_question(question, list(QUERIES.keys()))
    # If a key is configured, provider errors are surfaced transparently.
    # Deterministic routing is only used when no key is configured.
    if llm_result.get("error"):
        return {
            "status": "error",
            "title": "AI analytics unavailable",
            "message": llm_result.get("message", "The configured AI provider could not process the request."),
            "error_code": llm_result.get("error_code", "llm_error"),
            "http_status": llm_result.get("status_code", 502),
            "interpretation": {"mode": "llm_error", "model": llm_result.get("model")},
        }
    intent = llm_result.get("intent")
    if llm_result.get("mode") == "deterministic_fallback" and intent is None:
        intent = _intent(question)
    routing_mode = llm_result.get("mode", "deterministic_fallback")
    if intent is None:
        return {
            "status": "unsupported",
            "message": "I couldn't map that question to an approved metric or analysis yet.",
            "supported_questions": [
                "Show business performance summary", "Which stores have the highest GMV?",
                "Show daily GMV trend", "Show sales by product category",
                "Show orders by status", "Compare average delivery time by store",
            ],
        }
    spec = QUERIES[intent]
    try:
        rows = _execute(spec)
    except Exception as exc:
        return {"status": "error", "title": spec["title"],
                "message": "The approved warehouse query could not be completed.",
                "detail": str(exc)[:500]}
    return {
        "status": "success", "intent": intent, "title": spec["title"],
        "description": spec["description"], "window_days": 30,
        "source_models": (
            ["analytics.fct_orders", "analytics.dim_stores"] if intent in ("top_stores", "delivery_time")
            else ["analytics.mart_product_category"] if intent == "category_sales"
            else ["analytics.fct_orders"]
        ),
        "rows": rows, "row_count": len(rows),
        "interpretation": {"mode": routing_mode, "model": llm_result.get("model"), "reason": llm_result.get("reason")},
        "governance": {"mode": "approved_sql_template", "read_only": True,
                       "user_sql_executed": False,
                       "row_limit": 20 if intent not in ("summary", "daily_gmv") else 31,
                       "statement_timeout_ms": 5000},
    }

def metric_catalogue() -> dict[str, Any]:
    return {
        "llm": llm_configuration(),
        "metrics": CATALOG,
        "supported_analyses": [
            {"id": key, "title": spec["title"], "description": spec["description"]}
            for key, spec in QUERIES.items()
        ],
        "execution_policy": {
            "sql_generation": "Deterministic intent routing to reviewed SQL templates",
            "allowed_schemas": ["analytics"], "read_only": True,
            "statement_timeout_ms": 5000, "external_llm": False,
        },
    }
