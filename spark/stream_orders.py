import os
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, from_json, to_timestamp, window, count, sum as sum_
from pyspark.sql.types import StructType, StructField, StringType, DoubleType

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "redpanda:9092")
TOPIC = os.getenv("KAFKA_TOPIC", "order-events")
OUTPUT_ROOT = os.getenv("SPARK_OUTPUT_ROOT", "/opt/spark-data/output")
CHECKPOINT_ROOT = os.getenv("SPARK_CHECKPOINT_ROOT", "/opt/spark-data/checkpoints")
STARTING_OFFSETS = os.getenv("SPARK_STARTING_OFFSETS", "latest")
WATERMARK = os.getenv("SPARK_WATERMARK", "2 minutes")
TRIGGER = os.getenv("SPARK_TRIGGER", "5 seconds")

# Keep the event fields already proven to parse in the user's running stream.
schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("event_type", StringType(), True),
    StructField("order_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("store_id", StringType(), True),
    StructField("total_amount", DoubleType(), True),
    StructField("order_status", StringType(), True),
    StructField("event_time", StringType(), True),
])

spark = (
    SparkSession.builder
    .appName("QuickCommerceOrderStream")
    .config("spark.sql.shuffle.partitions", "2")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

raw = (
    spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", BOOTSTRAP)
    .option("subscribe", TOPIC)
    .option("startingOffsets", STARTING_OFFSETS)
    .option("failOnDataLoss", "false")
    .load()
)

events = (
    raw.select(from_json(col("value").cast("string"), schema).alias("e"))
    .select("e.*")
    .withColumn("event_ts", to_timestamp(col("event_time")))
    .filter(
        col("event_id").isNotNull()
        & col("order_id").isNotNull()
        & col("event_ts").isNotNull()
    )
    .withWatermark("event_ts", WATERMARK)
    .dropDuplicates(["event_id"])
)

aggregates = (
    events
    .groupBy(window(col("event_ts"), "1 minute"), col("store_id"))
    .agg(
        count("order_id").alias("order_count"),
        sum_("total_amount").alias("gmv")
    )
)

query = (
    aggregates.writeStream
    .queryName("quickcommerce_order_window_parquet")
    .outputMode("append")
    .format("parquet")
    .option("path", f"{OUTPUT_ROOT}/event_window_aggregates")
    .option("checkpointLocation", f"{CHECKPOINT_ROOT}/order-window-parquet")
    .trigger(processingTime=TRIGGER)
    .start()
)

print(f"Spark streaming started: topic={TOPIC}, bootstrap={BOOTSTRAP}")
print(f"Parquet aggregates: {OUTPUT_ROOT}/event_window_aggregates")
print(f"Watermark={WATERMARK}, trigger={TRIGGER}")
query.awaitTermination()
