"""Generate a deterministic, relational synthetic QuickCommerce dataset.

Examples (run from the project root):
  python database/generate_synthetic_data.py
  python database/generate_synthetic_data.py --orders 10000 --customers 2000
  python database/generate_synthetic_data.py --orders 100000 --seed 42

The generator replaces only qc_* tables. It does NOT delete the original MVP
orders or processed_events tables used by the existing API smoke test.
"""
from __future__ import annotations

import argparse
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid5, NAMESPACE_URL

import psycopg

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "database" / "schema_v2.sql"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://qc_user:qc_password@localhost:5432/quickcommerce",
)
CITIES = ["Bengaluru", "Mumbai", "Pune", "Hyderabad", "Delhi", "Chennai", "Kolkata", "Jaipur", "Ahmedabad", "Lucknow"]
REGIONS = {"Bengaluru":"South", "Mumbai":"West", "Pune":"West", "Hyderabad":"South", "Delhi":"North", "Chennai":"South", "Kolkata":"East", "Jaipur":"North", "Ahmedabad":"West", "Lucknow":"North"}
FIRST_NAMES = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Ishaan", "Aanya", "Diya", "Ananya", "Sara", "Myra", "Aadhya", "Kabir", "Reyansh", "Kiara", "Riya"]
LAST_NAMES = ["Sharma", "Verma", "Iyer", "Patel", "Reddy", "Gupta", "Mehta", "Nair", "Singh", "Khan", "Das", "Rao"]
CATEGORIES = {
    "Dairy": [("Milk", 30, 90), ("Curd", 25, 80), ("Paneer", 70, 180), ("Butter", 45, 120)],
    "Fruits": [("Apples", 90, 220), ("Bananas", 30, 80), ("Oranges", 45, 120), ("Grapes", 60, 150)],
    "Vegetables": [("Tomatoes", 20, 70), ("Potatoes", 20, 60), ("Onions", 25, 80), ("Spinach", 15, 50)],
    "Bakery": [("Bread", 30, 75), ("Burger Buns", 35, 90), ("Croissant", 50, 140)],
    "Beverages": [("Water", 10, 40), ("Juice", 40, 130), ("Coffee", 90, 300)],
    "Snacks": [("Chips", 20, 60), ("Biscuits", 10, 80), ("Nuts", 80, 250)],
    "Household": [("Dishwash Liquid", 65, 180), ("Detergent", 90, 260), ("Tissues", 35, 110)],
    "Personal Care": [("Shampoo", 75, 280), ("Soap", 25, 100), ("Toothpaste", 45, 150)],
}
PAYMENT_METHODS = ["UPI", "CARD", "CASH", "WALLET"]
ORDER_STATUSES = ["DELIVERED", "CANCELLED", "PLACED", "ACCEPTED", "PACKED", "DISPATCHED"]


def stable_id(seed: int, kind: str, number: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"quickcommerce:{seed}:{kind}:{number}")


def money(value: Decimal | float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def copy_rows(cur, table: str, columns: str, rows, batch_size: int = 5000) -> int:
    total = 0
    sql = f"COPY {table} ({columns}) FROM STDIN"
    with cur.copy(sql) as copy:
        batch = []
        for row in rows:
            batch.append(row)
            if len(batch) >= batch_size:
                for item in batch:
                    copy.write_row(item)
                total += len(batch)
                batch.clear()
        for item in batch:
            copy.write_row(item)
        total += len(batch)
    return total


def generate(args) -> None:
    rng = random.Random(args.seed)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    run_id = stable_id(args.seed, "dataset-run", args.orders)
    customer_ids = [stable_id(args.seed, "customer", i) for i in range(args.customers)]
    store_ids = [stable_id(args.seed, "store", i) for i in range(args.stores)]
    product_ids = [stable_id(args.seed, "product", i) for i in range(args.products)]
    product_prices = []

    print(f"Connecting to PostgreSQL: {DATABASE_URL.split('@')[-1]}")
    started = time.perf_counter()
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        conn.execute("TRUNCATE qc_order_events, qc_payments, qc_order_items, qc_orders, qc_inventory, qc_products, qc_stores, qc_customers CASCADE")
        with conn.cursor() as cur:
            print("Generating customers...")
            def customers():
                for i, cid in enumerate(customer_ids):
                    name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                    yield (cid, name, f"customer{i+1:06d}@example.test", rng.choice(CITIES), now - timedelta(days=rng.randint(1, 900)))
            n = copy_rows(cur, "qc_customers", "customer_id,full_name,email,city,signup_at", customers())
            print(f"  customers: {n:,}")

            print("Generating stores and products...")
            def stores():
                for i, sid in enumerate(store_ids):
                    city = CITIES[i % len(CITIES)]
                    yield (sid, f"QuickCart {city} {i+1:03d}", city, REGIONS[city], now - timedelta(days=rng.randint(90, 1500)))
            n = copy_rows(cur, "qc_stores", "store_id,store_name,city,region,opened_at", stores())
            print(f"  stores: {n:,}")

            def products():
                templates = [(cat, item, lo, hi) for cat, values in CATEGORIES.items() for item, lo, hi in values]
                for i, pid in enumerate(product_ids):
                    cat, item, lo, hi = templates[i % len(templates)]
                    variant = i // len(templates) + 1
                    price = money(rng.uniform(lo, hi))
                    product_prices.append(price)
                    yield (pid, f"SKU-{i+1:06d}", f"{item} {variant}" if variant > 1 else item, cat, price, True)
            n = copy_rows(cur, "qc_products", "product_id,sku,product_name,category,unit_price,is_active", products())
            print(f"  products: {n:,}")

            print("Generating store-product inventory...")
            # Select unique store/product pairs without creating a full Cartesian product.
            pair_count = min(args.inventory, args.stores * args.products)
            pairs = set()
            while len(pairs) < pair_count:
                pairs.add((rng.randrange(args.stores), rng.randrange(args.products)))
            def inventory():
                for si, pi in sorted(pairs):
                    on_hand = rng.randint(0, 180)
                    reserved = rng.randint(0, min(on_hand, 20))
                    yield (store_ids[si], product_ids[pi], on_hand, reserved, now - timedelta(minutes=rng.randint(0, 10080)))
            n = copy_rows(cur, "qc_inventory", "store_id,product_id,on_hand_quantity,reserved_quantity,updated_at", inventory())
            print(f"  inventory: {n:,}")

            print("Generating orders, items, payments and lifecycle events...")
            item_count = 0
            payment_count = 0
            event_count = 0
            # Stream rows to COPY in bounded batches to avoid holding all generated rows in memory.
            def order_rows():
                for i in range(args.orders):
                    oid = stable_id(args.seed, "order", i)
                    customer = customer_ids[rng.randrange(len(customer_ids))]
                    store = store_ids[rng.randrange(len(store_ids))]
                    status = rng.choices(ORDER_STATUSES, weights=[72, 7, 4, 5, 4, 8], k=1)[0]
                    ordered_at = now - timedelta(minutes=rng.randint(0, args.days * 24 * 60))
                    yield (oid, customer, store, status, Decimal("0.00"), ordered_at, None, run_id)
            # Order totals are updated after line items are generated; initially zero is valid.
            status_for_order = {}
            original_order_rows = order_rows
            def order_rows_with_status():
                for row in original_order_rows():
                    status_for_order[row[0]] = row[3]
                    yield row
            n = copy_rows(cur, "qc_orders", "order_id,customer_id,store_id,order_status,total_amount,ordered_at,delivery_minutes,dataset_run_id", order_rows_with_status())
            print(f"  orders: {n:,}")

            order_totals = {}
            delivery_values = {}
            def item_rows():
                nonlocal item_count
                for i in range(args.orders):
                    oid = stable_id(args.seed, "order", i)
                    count = rng.choices([1, 2, 3, 4, 5], weights=[18, 32, 27, 16, 7], k=1)[0]
                    chosen = rng.sample(range(args.products), k=min(count, args.products))
                    total = Decimal("0.00")
                    for j, pi in enumerate(chosen):
                        unit = product_prices[pi]
                        qty = rng.randint(1, 3)
                        line = money(unit * qty)
                        total += line
                        item_count += 1
                        yield (stable_id(args.seed, f"order-item-{i}", j), oid, product_ids[pi], qty, unit, line)
                    order_totals[oid] = total
                    delivery_values[oid] = rng.randint(8, 45) if rng.random() < 0.93 and status_for_order[oid] == "DELIVERED" else None
            n = copy_rows(cur, "qc_order_items", "order_item_id,order_id,product_id,quantity,unit_price,line_total", item_rows(), batch_size=5000)
            print(f"  order items: {n:,}")
            cur.executemany("UPDATE qc_orders SET total_amount=%s, delivery_minutes=%s WHERE order_id=%s", [(total, delivery_values[oid], oid) for oid, total in order_totals.items()])

            # Build payment and event rows from persisted orders to ensure totals/statuses match.
            order_records = cur.execute("SELECT order_id, order_status, total_amount, ordered_at FROM qc_orders ORDER BY ordered_at").fetchall()
            def payments():
                nonlocal payment_count
                for i, (oid, status, amount, ordered_at) in enumerate(order_records):
                    if status == "CANCELLED":
                        pstatus = rng.choices(["REFUNDED", "FAILED", "PENDING"], [25, 55, 20], k=1)[0]
                    else:
                        pstatus = rng.choices(["SUCCESS", "FAILED", "PENDING"], [94, 3, 3], k=1)[0]
                    payment_count += 1
                    yield (stable_id(args.seed, "payment", i), oid, rng.choice(PAYMENT_METHODS), pstatus, amount, ordered_at + timedelta(seconds=rng.randint(1, 90)) if pstatus == "SUCCESS" else None)
            n = copy_rows(cur, "qc_payments", "payment_id,order_id,payment_method,payment_status,amount,paid_at", payments())
            print(f"  payments: {n:,}")

            def events():
                nonlocal event_count
                for i, (oid, status, amount, ordered_at) in enumerate(order_records):
                    sequence = ["ORDER_PLACED", "ORDER_ACCEPTED", "ORDER_PACKED", "ORDER_DISPATCHED", "ORDER_DELIVERED"]
                    if status == "CANCELLED":
                        sequence = ["ORDER_PLACED", "ORDER_CANCELLED"]
                    elif status in ("PLACED", "ACCEPTED", "PACKED", "DISPATCHED"):
                        last = {"PLACED": 1, "ACCEPTED": 2, "PACKED": 3, "DISPATCHED": 4}[status]
                        sequence = sequence[:last]
                    for j, event_type in enumerate(sequence):
                        event_count += 1
                        event_time = ordered_at + timedelta(minutes=j * rng.randint(1, 5))
                        payload = psycopg.types.json.Jsonb({"order_id": str(oid), "event_type": event_type, "amount": float(amount), "synthetic": True})
                        yield (stable_id(args.seed, f"order-event-{i}", j), oid, event_type, event_time, payload)
            n = copy_rows(cur, "qc_order_events", "event_id,order_id,event_type,event_time,payload", events(), batch_size=5000)
            print(f"  order events: {n:,}")

        conn.commit()
        print("\nValidating generated dataset...")
        checks = {
            "customers": "SELECT COUNT(*) FROM qc_customers",
            "stores": "SELECT COUNT(*) FROM qc_stores",
            "products": "SELECT COUNT(*) FROM qc_products",
            "inventory": "SELECT COUNT(*) FROM qc_inventory",
            "orders": "SELECT COUNT(*) FROM qc_orders",
            "order_items": "SELECT COUNT(*) FROM qc_order_items",
            "payments": "SELECT COUNT(*) FROM qc_payments",
            "order_events": "SELECT COUNT(*) FROM qc_order_events",
            "orders_missing_customer": "SELECT COUNT(*) FROM qc_orders o LEFT JOIN qc_customers c USING(customer_id) WHERE c.customer_id IS NULL",
            "orders_missing_store": "SELECT COUNT(*) FROM qc_orders o LEFT JOIN qc_stores s USING(store_id) WHERE s.store_id IS NULL",
            "items_missing_order": "SELECT COUNT(*) FROM qc_order_items i LEFT JOIN qc_orders o USING(order_id) WHERE o.order_id IS NULL",
            "items_missing_product": "SELECT COUNT(*) FROM qc_order_items i LEFT JOIN qc_products p USING(product_id) WHERE p.product_id IS NULL",
            "orders_with_item_total_mismatch": "SELECT COUNT(*) FROM (SELECT o.order_id FROM qc_orders o JOIN qc_order_items i USING(order_id) GROUP BY o.order_id,o.total_amount HAVING o.total_amount <> SUM(i.line_total)) x",
        }
        results = {}
        for label, query in checks.items():
            results[label] = conn.execute(query).fetchone()[0]
            print(f"  {label}: {results[label]:,}")
        failures = [k for k, v in results.items() if k.startswith(("orders_missing", "items_missing", "orders_with_item")) and v != 0]
        if failures:
            raise RuntimeError(f"Data validation failed: {failures}")
        elapsed = time.perf_counter() - started
        print(f"\nSUCCESS: generated and validated dataset run {run_id}")
        print(f"Elapsed time: {elapsed:.2f} seconds")
        print("Note: counts above are actual database query results from this run.")


def parse_args():
    parser = argparse.ArgumentParser(description="Generate reproducible synthetic QuickCommerce data")
    parser.add_argument("--customers", type=int, default=10000)
    parser.add_argument("--stores", type=int, default=100)
    parser.add_argument("--products", type=int, default=5000)
    parser.add_argument("--inventory", type=int, default=100000)
    parser.add_argument("--orders", type=int, default=100000)
    parser.add_argument("--days", type=int, default=30, help="Order history window")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    args = parser.parse_args()
    for field in ("customers", "stores", "products", "inventory", "orders", "days"):
        if getattr(args, field) <= 0:
            parser.error(f"--{field} must be greater than zero")
    if args.inventory > args.stores * args.products:
        parser.error("--inventory cannot exceed stores multiplied by products")
    return args


if __name__ == "__main__":
    try:
        generate(parse_args())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
