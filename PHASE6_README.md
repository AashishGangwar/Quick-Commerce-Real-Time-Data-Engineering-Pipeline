# Phase 6 — Observability and System Lineage

Adds `GET /observability` and `GET /lineage/details`, a Streamlit observability dashboard, and a read-only API smoke test.

## Deploy safely
1. Keep a backup of the project and do not remove the PostgreSQL Docker volume.
2. Copy the patch files into matching paths, overwriting only those files.
3. From the project root run:
   `docker compose up -d --build --no-deps api dashboard`
4. Run `python tests/phase6_test.py`.
5. Open http://localhost:8501.

Do not run `docker compose down -v`. This patch does not reset the database and does not restart PostgreSQL, Redpanda, worker or Spark.

## Limits
- Consumer lag uses committed offsets for `qc-event-workers`; before the group commits an offset it may be unavailable.
- Spark freshness is inferred from Parquet file modification times, not Spark batch progress events.
- Worker is not yet exposing a dedicated heartbeat.
- Warehouse readiness checks model presence, not dbt run timestamp/freshness.
- Lineage is system-level, not column-level/OpenLineage.
- These are local development diagnostics, not secured production monitoring.
