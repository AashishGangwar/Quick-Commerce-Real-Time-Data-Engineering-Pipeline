# Phase 1 — Synthetic data foundation

This phase adds a separate set of `qc_*` relational tables. It intentionally does not delete or modify the original MVP `orders` and `processed_events` tables, so the existing FastAPI/Kafka smoke test remains usable.

## Generate the default dataset

Run these commands from the project root in PowerShell:

```powershell
python -m pip install "psycopg[binary]==3.2.3"
$env:DATABASE_URL="postgresql://qc_user:qc_password@localhost:5432/quickcommerce"
python database/generate_synthetic_data.py
```

Default targets: 10,000 customers, 100 stores, 5,000 products, 100,000 store-product inventory rows and 100,000 orders. Order items, payments and lifecycle events are generated with relational keys. The script reports actual counts queried from PostgreSQL and checks referential integrity and order-total reconciliation.

## Start smaller first (recommended for the first run)

```powershell
python database/generate_synthetic_data.py --customers 2000 --stores 20 --products 1000 --inventory 10000 --orders 10000 --seed 42
```

## Independently validate

```powershell
python -m pip install "psycopg[binary]==3.2.3"
python tests/validate_dataset.py
```

## Important behavior

- Re-running the generator replaces only data in the `qc_*` tables.
- The original MVP `orders` and `processed_events` tables are preserved.
- The generator uses a fixed seed by default, so the generated business relationships and random choices are reproducible. Event/order timestamps are anchored to the run time.
- The data is synthetic and must be described as synthetic in project documentation and interviews.
- Do not use `docker compose down -v`; it deletes the database volume.
