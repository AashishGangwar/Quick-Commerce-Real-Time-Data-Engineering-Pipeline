# Phase 7 — Governed AI Analytics (initial implementation)

## What this adds
- `POST /ai/query`: deterministic natural-language intent routing to reviewed SQL templates.
- `GET /ai/catalog`: metric definitions, supported analyses and execution policy.
- Streamlit AI Analytics section with question input, result table, basic chart and governance details.
- `tests/phase7_test.py`: API smoke test.

## Important implementation boundary
This is a governed natural-language analytics assistant, not an LLM integration yet. It uses deterministic phrase/intent matching and fixed SQL templates. No user-authored SQL is accepted or executed, and no external model receives data. This makes the first version reproducible and safe. A model provider can be added later behind the same intent/semantic boundary.

## Supported questions
- Show business performance summary
- Which stores have the highest GMV?
- Show daily GMV trend
- Show sales by product category
- Show orders by status
- Compare average delivery time by store

All current analyses use a 30-day window. The approved queries read only from `analytics.fct_orders`, `analytics.dim_stores`, and `analytics.mart_product_category`.

## Install into existing recovered project
Extract this ZIP into the root of `QuickCommerce-Intelligence-Recoverd`, allowing it to merge folders and replace only:
- `app/main.py`
- `dashboard/app.py`

It adds:
- `app/semantic_analytics.py`
- `tests/phase7_test.py`

Do not replace the entire project folder. Keep your existing `.env`, database volume and Spark `data` directory.

## Rebuild only API and dashboard
From the project root:

```powershell
docker compose -p quickcommerce-intelligence -f .\docker-compose.yml up -d --build --no-deps api dashboard
```

## Test
In PowerShell on the host:

```powershell
python tests/phase7_test.py
```

Then open `http://localhost:8501` and use the AI Analytics section.

## Governance
- Read-only transaction (`SET TRANSACTION READ ONLY`)
- 5-second statement timeout
- SQL templates are authored in code, not supplied by the user
- Queries reference only approved analytics models
- Result limits are embedded in the SQL templates
- Unsupported questions return supported examples instead of attempting arbitrary SQL

## Known limitations
- Intent matching is deterministic, not generative LLM reasoning.
- Date window is currently fixed to the last 30 days.
- No authentication or per-user permissions.
- No query audit table yet.
- Category order counts are aggregated from the daily/category mart and may count an order in multiple categories.
