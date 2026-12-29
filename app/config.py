import os
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://qc_user:qc_password@localhost:5432/quickcommerce")
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = "order-events"
