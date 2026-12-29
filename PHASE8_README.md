# Phase 8 — Dashboard and AI experience

## What changed
- Reworked the Streamlit dashboard into a dark operations console with six workspaces:
  Overview, Live operations, Pipeline observability, Data quality, Lineage and AI analytics.
- Added operational KPI cards, service health tables, Kafka offset visibility, Spark output/checkpoint visibility, data-quality summary, and an explicit system-lineage view.
- AI analytics keeps the approved read-only SQL-template architecture. The LLM classifies intent only; it does not generate SQL.
- When `OPENAI_API_KEY` is configured but the provider fails (including HTTP 429 / `insufficient_quota`), the API now returns a surfaced error rather than silently switching to deterministic routing.
- The dashboard displays a clear credits-exhausted message for `insufficient_quota`.
- Deterministic routing remains available only when no API key is configured.

## Apply
Replace the project files with this package's files, preserving your existing `.env` locally. Do not overwrite your local `.env` with any example file.
Rebuild the API and dashboard containers:
```powershell
docker compose -p quickcommerce-intelligence -f .\docker-compose.yml up -d --build api dashboard
```
Then run:
```powershell
python tests/phase8_test.py
```
Open the dashboard at `http://localhost:8501`.

## Notes
- The UI uses Streamlit and CSS; it is a polished portfolio dashboard, not a React application.
- The platform remains a local single-node development environment.
- Spark, Kafka and warehouse metrics are real observations from the local stack. The sample data is synthetic.
- No performance or production-scale claims are implied.
