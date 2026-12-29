import os, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from kafka import KafkaConsumer, TopicPartition
from app.config import KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC
from app.db import get_conn

SPARK_DATA_DIR = Path(os.getenv("SPARK_DATA_DIR", "/opt/spark-data"))
REDPANDA_ADMIN_URL = os.getenv("REDPANDA_ADMIN_URL", "http://redpanda:9644")
CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "qc-event-workers-v2")

def _db_health():
    start = time.perf_counter()
    with get_conn() as conn:
        conn.execute("SELECT 1")
    return {"status": "healthy", "latency_ms": round((time.perf_counter()-start)*1000, 2)}

def _redpanda_health():
    start = time.perf_counter()
    r = requests.get(f"{REDPANDA_ADMIN_URL}/v1/status/ready", timeout=2)
    r.raise_for_status()
    return {"status": "healthy", "latency_ms": round((time.perf_counter()-start)*1000, 2)}

def _database_metrics():
    with get_conn() as conn:
        o = conn.execute("""SELECT COUNT(*), COALESCE(SUM(total_amount),0),
            COALESCE(AVG(total_amount),0), MAX(created_at) FROM orders""").fetchone()
        e = conn.execute("""SELECT COUNT(*), COUNT(DISTINCT event_id),
            MAX(processed_at) FROM processed_events""").fetchone()
        marts = conn.execute("""SELECT table_name FROM information_schema.tables
            WHERE table_schema='analytics' AND table_name IN
            ('fct_orders','mart_store_daily','mart_product_category')""").fetchall()
    return {"orders": int(o[0] or 0), "gmv": float(o[1] or 0), "aov": float(o[2] or 0),
        "latest_order_at": o[3].isoformat() if o[3] else None,
        "events_processed": int(e[0] or 0), "unique_events_processed": int(e[1] or 0),
        "latest_event_processed_at": e[2].isoformat() if e[2] else None,
        "warehouse_models_present": sorted(x[0] for x in marts)}

def _spark_metrics():
    output = SPARK_DATA_DIR / "output" / "event_window_aggregates"
    checkpoint = SPARK_DATA_DIR / "checkpoints" / "order-window-parquet"
    files = [p for p in output.rglob("*.parquet") if p.is_file()] if output.exists() else []
    latest = max((p.stat().st_mtime for p in files), default=None)
    return {"status": "producing" if files else "no_output_detected",
        "parquet_file_count": len(files),
        "latest_output_at": datetime.fromtimestamp(latest, timezone.utc).isoformat() if latest else None,
        "checkpoint_directory_present": checkpoint.exists()}

def _consumer_lag():
    consumer = None
    try:
        consumer = KafkaConsumer(
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
    group_id=CONSUMER_GROUP,
    enable_auto_commit=False,
    request_timeout_ms=15000,
    session_timeout_ms=10000,
    api_version_auto_timeout_ms=5000
)
        partitions = consumer.partitions_for_topic(KAFKA_TOPIC) or set()
        tps = [TopicPartition(KAFKA_TOPIC, p) for p in partitions]
        if not tps:
            return {"status":"unknown","total_lag":None,"partitions":[]}
        committed = {tp: consumer.committed(tp) for tp in tps}
        ends = consumer.end_offsets(tps)
        rows, total, known = [], 0, True
        for tp in tps:
            current, end = committed.get(tp), ends.get(tp, 0)
            lag = max(0, end-current) if current is not None else None
            if lag is None: known = False
            else: total += lag
            rows.append({"partition":tp.partition,"committed_offset":current,
                "latest_offset":end,"lag":lag})
        return {"status":"available" if known else "offset_not_committed_yet",
            "consumer_group":CONSUMER_GROUP,"total_lag":total if known else None,"partitions":rows}
    except Exception as exc:
        return {"status":"unavailable","total_lag":None,"error":str(exc)}
    finally:
        if consumer is not None: consumer.close()

def _quality_metrics():
    try:
        with get_conn() as conn:
            row = conn.execute("""SELECT run_id, started_at, completed_at, total_checks,
                passed_checks, failed_checks, quality_score FROM analytics.dq_runs
                ORDER BY started_at DESC LIMIT 1""").fetchone()
        if not row: return {"status":"not_run"}
        return {"status":"available","run_id":str(row[0]),
            "started_at":row[1].isoformat() if row[1] else None,
            "completed_at":row[2].isoformat() if row[2] else None,
            "total_checks":row[3],"passed_checks":row[4],"failed_checks":row[5],
            "quality_score":float(row[6]) if row[6] is not None else None}
    except Exception as exc:
        return {"status":"not_available","reason":str(exc)}

def get_observability_snapshot():
    services = {}
    for name, fn in (("postgres",_db_health),("redpanda",_redpanda_health)):
        try: services[name] = fn()
        except Exception as exc: services[name] = {"status":"unhealthy","error":str(exc)}
    try: database = _database_metrics()
    except Exception as exc: database = {"error":str(exc)}
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"services":services,
        "database":database,"spark":_spark_metrics(),"kafka_consumer":_consumer_lag(),
        "data_quality":_quality_metrics(),
        "lineage":[
          {"name":"Operational API","technology":"FastAPI","output":"orders table + order-events topic"},
          {"name":"Event broker","technology":"Redpanda / Kafka API","output":"order-events topic"},
          {"name":"Event consumer","technology":"Python KafkaConsumer","output":"processed_events table"},
          {"name":"Stream processing","technology":"PySpark Structured Streaming","output":"minute/store Parquet aggregates"},
          {"name":"Warehouse transformation","technology":"dbt + PostgreSQL","output":"analytics dimensions, facts and marts"},
          {"name":"Data quality","technology":"Python SQL checks","output":"analytics.dq_runs + analytics.dq_results"}]}
