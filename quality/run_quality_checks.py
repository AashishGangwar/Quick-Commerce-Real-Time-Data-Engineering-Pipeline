import os
import sys
import uuid
from datetime import datetime, timezone

import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://qc_user:qc_password@localhost:5432/quickcommerce",
)

def scalar(cur, sql):
    cur.execute(sql)
    row = cur.fetchone()
    return row[0] if row else None

def main():
    run_id = str(uuid.uuid4())
    checks = []

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                create schema if not exists analytics;
                create table if not exists analytics.dq_runs (
                    run_id uuid primary key,
                    started_at timestamptz not null,
                    completed_at timestamptz,
                    total_checks integer not null default 0,
                    passed_checks integer not null default 0,
                    failed_checks integer not null default 0,
                    quality_score numeric(5,2)
                );
                create table if not exists analytics.dq_results (
                    result_id bigserial primary key,
                    run_id uuid not null references analytics.dq_runs(run_id),
                    check_name text not null,
                    severity text not null,
                    status text not null,
                    observed_value text,
                    expected_rule text,
                    details text
                );
            """)
            cur.execute(
                "insert into analytics.dq_runs(run_id, started_at) values (%s, %s)",
                (run_id, datetime.now(timezone.utc)),
            )

            def add(name, sql, rule, severity="ERROR"):
                observed = scalar(cur, sql)
                passed = observed == 0
                checks.append({
                    "name": name,
                    "severity": severity,
                    "status": "PASS" if passed else "FAIL",
                    "observed": str(observed),
                    "rule": rule,
                })

            # Completeness and uniqueness
            add("orders_primary_key_nulls",
                "select count(*) from public.qc_orders where order_id is null",
                "order_id must never be NULL")
            add("orders_duplicate_ids",
                "select count(*) from (select order_id from public.qc_orders group by order_id having count(*) > 1) x",
                "order_id must be unique")
            add("order_items_primary_key_nulls",
                "select count(*) from public.qc_order_items where order_item_id is null",
                "order_item_id must never be NULL")
            add("order_items_duplicate_ids",
                "select count(*) from (select order_item_id from public.qc_order_items group by order_item_id having count(*) > 1) x",
                "order_item_id must be unique")

            # Referential integrity
            add("orphan_order_items",
                """select count(*) from public.qc_order_items i
                   left join public.qc_orders o using(order_id)
                   where o.order_id is null""",
                "every order item must reference an existing order")
            add("orphan_order_customers",
                """select count(*) from public.qc_orders o
                   left join public.qc_customers c using(customer_id)
                   where c.customer_id is null""",
                "every order must reference an existing customer")
            add("orphan_order_stores",
                """select count(*) from public.qc_orders o
                   left join public.qc_stores s using(store_id)
                   where s.store_id is null""",
                "every order must reference an existing store")
            add("orphan_order_item_products",
                """select count(*) from public.qc_order_items i
                   left join public.qc_products p using(product_id)
                   where p.product_id is null""",
                "every order item must reference an existing product")

            # Business rules
            add("negative_order_amounts",
                "select count(*) from public.qc_orders where total_amount < 0",
                "order total must be >= 0")
            add("non_positive_item_quantity",
                "select count(*) from public.qc_order_items where quantity <= 0",
                "item quantity must be > 0")
            add("negative_item_line_totals",
                "select count(*) from public.qc_order_items where line_total < 0",
                "item line total must be >= 0")
            add("invalid_order_statuses",
                """select count(*) from public.qc_orders
                   where order_status not in ('DELIVERED','CANCELLED','PLACED','ACCEPTED','PACKED','DISPATCHED')""",
                "order status must be in the approved lifecycle list")
            add("delivered_orders_missing_delivery_minutes",
                """select count(*) from public.qc_orders
                   where order_status = 'DELIVERED' and delivery_minutes is null""",
                "delivered orders must have delivery duration",
                severity="WARN")

            # Source-to-warehouse reconciliation
            source_orders = scalar(cur, "select count(*) from public.qc_orders")
            warehouse_orders = scalar(cur, "select count(*) from analytics.fct_orders")
            checks.append({
                "name": "orders_source_to_warehouse_count",
                "severity": "ERROR",
                "status": "PASS" if source_orders == warehouse_orders else "FAIL",
                "observed": f"source={source_orders}; warehouse={warehouse_orders}",
                "rule": "source and warehouse order counts must match",
            })
            source_items = scalar(cur, "select count(*) from public.qc_order_items")
            warehouse_items = scalar(cur, "select count(*) from analytics.fct_order_items")
            checks.append({
                "name": "order_items_source_to_warehouse_count",
                "severity": "ERROR",
                "status": "PASS" if source_items == warehouse_items else "FAIL",
                "observed": f"source={source_items}; warehouse={warehouse_items}",
                "rule": "source and warehouse order-item counts must match",
            })

            # Store all outcomes, including warnings, for auditability.
            for item in checks:
                cur.execute("""
                    insert into analytics.dq_results
                    (run_id, check_name, severity, status, observed_value, expected_rule, details)
                    values (%s, %s, %s, %s, %s, %s, %s)
                """, (run_id, item["name"], item["severity"], item["status"],
                      item["observed"], item["rule"], None))

            errors = [x for x in checks if x["severity"] == "ERROR"]
            failed_errors = [x for x in errors if x["status"] != "PASS"]
            passed = sum(x["status"] == "PASS" for x in checks)
            score = round(100 * passed / len(checks), 2) if checks else 100.0
            cur.execute("""
                update analytics.dq_runs
                set completed_at=%s, total_checks=%s, passed_checks=%s,
                    failed_checks=%s, quality_score=%s
                where run_id=%s
            """, (datetime.now(timezone.utc), len(checks), passed,
                  len(checks)-passed, score, run_id))

    print(f"QUALITY RUN: {run_id}")
    for item in checks:
        print(f"{item['status']:4} [{item['severity']}] {item['name']}: {item['observed']} | {item['rule']}")
    print(f"SUMMARY: {passed}/{len(checks)} passed | score={score:.2f}% | blocking_failures={len(failed_errors)}")
    print("RESULT: PHASE 5 DATA QUALITY PASSED" if not failed_errors else "RESULT: PHASE 5 DATA QUALITY FAILED")
    return 0 if not failed_errors else 1

if __name__ == "__main__":
    sys.exit(main())
