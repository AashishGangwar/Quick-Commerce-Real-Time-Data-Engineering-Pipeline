# QuickCommerce Intelligence — local MVP

Default stack: PostgreSQL + Redpanda (Kafka API) + FastAPI + Python Kafka consumer + Streamlit dashboard. An optional PySpark Structured Streaming example is in `spark/`.

## Requirements
- Docker Desktop with Docker Compose
- Python 3.10+ on your computer for the test and benchmark scripts
- Internet access for first-time image/dependency downloads

## Start
Extract the ZIP, open a terminal in this folder and run:

```bash
docker compose up --build
```

Wait for containers to start:
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Dashboard: http://localhost:8501
- PostgreSQL: localhost:5432, database `quickcommerce`, user `qc_user`, password `qc_password`
- Kafka-compatible broker: localhost:9092

## Smoke test
In a second terminal:

```bash
python -m pip install requests
python tests/smoke_test.py
```

It checks API/database health, creates an order, and checks the API's Kafka publish acknowledgement. Wait a few seconds for the worker, then inspect `/metrics` or the dashboard.

## Benchmark
```bash
python -m pip install requests
python benchmarks/load_test.py --events 100 --concurrency 5
```

After that succeeds, you can try:
```bash
python benchmarks/load_test.py --events 1000 --concurrency 10
```

Results append to `benchmarks/benchmark_results.csv`.

The benchmark measures successful HTTP submissions per second and client-observed POST `/orders` latency (average, p50, p95, max). This latency includes API work, PostgreSQL insertion, Kafka publish acknowledgement and network overhead. It is NOT Spark processing latency or Kafka-to-consumer latency. Record your machine specifications, Docker version, exact command and raw output for every run.

## Optional PySpark job
Requires Spark 3.5.x and Java 11 or 17. Run from project root:
```bash
spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1 spark/stream_orders.py
```
This reads the Kafka topic and computes one-minute store-level order counts and GMV. It is optional and not included in the default Compose stack.

## Implemented MVP scope
1. FastAPI accepts orders.
2. PostgreSQL stores operational order rows.
3. API publishes `ORDER_CREATED` events to Redpanda's Kafka API.
4. Python worker consumes events and persists them to `processed_events`.
5. `event_id` is a primary key; duplicate inserts are ignored.
6. API exposes basic order/GMV/AOV/event metrics, a simple system-level lineage path and a small static metric catalogue.
7. Streamlit displays metrics and definitions.

## Not implemented yet — do not claim as completed
- Debezium CDC
- Production-grade retry policy or dead-letter queue
- Distributed Spark cluster or production tuning
- OpenLineage / column-level lineage
- LLM natural-language-to-SQL (the current semantic catalogue is static)
- Authentication, authorization, secrets management or production hardening

## Useful SQL
```sql
SELECT COUNT(*) AS order_count, SUM(total_amount) AS gmv,
       AVG(total_amount) AS average_order_value FROM orders;

SELECT COUNT(*) AS processed_events,
       COUNT(DISTINCT event_id) AS unique_events FROM processed_events;
```

## Troubleshooting
- `docker compose ps` shows container status.
- `docker compose logs -f api worker redpanda postgres` shows logs.
- If ports 5432, 9092, 8000 or 8501 are busy, stop the process using them.
- `docker compose down -v` resets and DELETES the local database volume.

## Resume evidence policy
Never put expected or sample figures on a resume. Use only metrics measured on your own machine with saved commands, configuration, raw CSV output, calculation definitions and limitations. Label synthetic workloads and local-machine tests honestly; they do not prove production capacity.

## Phase 1 — synthetic relational dataset
See `database/README_PHASE1.md` for setup and run instructions. The generator creates the separate `qc_*` tables and preserves the original MVP tables. Start with the 10,000-order command in that guide, validate it, then scale to the default 100,000-order workload.
