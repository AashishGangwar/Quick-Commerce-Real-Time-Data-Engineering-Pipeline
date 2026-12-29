import json
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from kafka import KafkaProducer
from app.config import KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC
from app.db import get_conn
from app.observability import get_observability_snapshot
from app.semantic_analytics import answer_question, metric_catalogue

app = FastAPI(title="QuickCommerce Intelligence API", version="0.2.0")
producer = None

class OrderIn(BaseModel):
    customer_id: str = Field(min_length=1, max_length=40)
    store_id: str = Field(min_length=1, max_length=40)
    total_amount: float = Field(ge=0)
    order_status: str = "PLACED"

class AnalyticsQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)

def get_producer():
    global producer
    if producer is None:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
            value_serializer=lambda x: json.dumps(x).encode(),
            key_serializer=lambda x: x.encode(), acks="all", retries=5)
    return producer

@app.get("/")
def root():
    return {"name": "QuickCommerce Intelligence", "docs": "/docs"}

@app.get("/health")
def health():
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "database": "reachable"}
    except Exception as exc:
        raise HTTPException(503, str(exc))

@app.post("/orders", status_code=201)
def create_order(order: OrderIn):
    order_id, event_id = str(uuid4()), str(uuid4())
    now = datetime.now(timezone.utc)
    event = {"event_id": event_id, "event_type": "ORDER_CREATED",
             "order_id": order_id, "customer_id": order.customer_id,
             "store_id": order.store_id, "total_amount": order.total_amount,
             "order_status": order.order_status, "event_time": now.isoformat()}
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO orders (order_id,customer_id,store_id,order_status,total_amount,created_at) VALUES (%s,%s,%s,%s,%s,%s)",
                (order_id, order.customer_id, order.store_id, order.order_status, order.total_amount, now))
        metadata = get_producer().send(KAFKA_TOPIC, key=order_id, value=event).get(timeout=15)
        return {"order_id": order_id, "event_id": event_id, "topic": metadata.topic,
                "partition": metadata.partition, "offset": metadata.offset,
                "status": "accepted_and_published"}
    except Exception as exc:
        raise HTTPException(503, f"Order/event publish failed: {exc}")

@app.get("/metrics")
def metrics():
    with get_conn() as conn:
        o = conn.execute("SELECT COUNT(*),COALESCE(SUM(total_amount),0),COALESCE(AVG(total_amount),0) FROM orders").fetchone()
        e = conn.execute("SELECT COUNT(*),COUNT(DISTINCT event_id) FROM processed_events").fetchone()
    return {"orders_created": o[0], "gmv": float(o[1]), "average_order_value": float(o[2]),
            "events_processed": e[0], "unique_events_processed": e[1]}

@app.get("/lineage")
def lineage():
    return {"path": ["FastAPI order API", KAFKA_TOPIC, "Python consumer", "PostgreSQL processed_events"],
            "note": "MVP system-level lineage, not column-level lineage."}

@app.get("/semantic/metrics")
def semantic_metrics():
    return metric_catalogue()

@app.post("/ai/query")
def ai_query(payload: AnalyticsQuestion):
    result = answer_question(payload.question)
    if result.get("status") == "error":
        raise HTTPException(status_code=int(result.get("http_status", 503)), detail=result)
    return result

@app.get("/ai/catalog")
def ai_catalog():
    return metric_catalogue()

@app.get("/observability")
def observability():
    return get_observability_snapshot()

@app.get("/lineage/details")
def lineage_details():
    return {"stages": get_observability_snapshot()["lineage"], "scope": "system-level lineage; column-level lineage is not implemented"}
