import json, logging, time
from kafka import KafkaConsumer
from app.config import KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC
from app.db import get_conn
logging.basicConfig(level=logging.INFO)

def main():
    while True:
        try:
            consumer = KafkaConsumer(KAFKA_TOPIC,
                bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
                group_id="qc-event-workers", enable_auto_commit=False,
                auto_offset_reset="earliest",
                value_deserializer=lambda b: json.loads(b.decode()))
            logging.info("Listening to %s", KAFKA_TOPIC)
            for msg in consumer:
                e = msg.value
                with get_conn() as conn:
                    conn.execute(
                        "INSERT INTO processed_events (event_id,event_type,order_id,event_time,payload) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING",
                        (e["event_id"],e["event_type"],e["order_id"],e["event_time"],json.dumps(e)))
                consumer.commit()
        except Exception:
            logging.exception("Worker error; retrying in 5 seconds")
            time.sleep(5)
if __name__ == "__main__":
    main()
