-- Phase 1: reproducible synthetic QuickCommerce dataset.
-- These qc_* tables are deliberately separate from the original MVP tables
-- (orders and processed_events), so the working smoke-test application is preserved.

CREATE TABLE IF NOT EXISTS qc_customers (
    customer_id UUID PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL,
    signup_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS qc_stores (
    store_id UUID PRIMARY KEY,
    store_name TEXT NOT NULL,
    city TEXT NOT NULL,
    region TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS qc_products (
    product_id UUID PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price NUMERIC(10,2) NOT NULL CHECK (unit_price > 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS qc_inventory (
    store_id UUID NOT NULL REFERENCES qc_stores(store_id),
    product_id UUID NOT NULL REFERENCES qc_products(product_id),
    on_hand_quantity INTEGER NOT NULL CHECK (on_hand_quantity >= 0),
    reserved_quantity INTEGER NOT NULL CHECK (reserved_quantity >= 0 AND reserved_quantity <= on_hand_quantity),
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (store_id, product_id)
);

CREATE TABLE IF NOT EXISTS qc_orders (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL REFERENCES qc_customers(customer_id),
    store_id UUID NOT NULL REFERENCES qc_stores(store_id),
    order_status TEXT NOT NULL CHECK (order_status IN ('DELIVERED','CANCELLED','PLACED','ACCEPTED','PACKED','DISPATCHED')),
    total_amount NUMERIC(12,2) NOT NULL CHECK (total_amount >= 0),
    ordered_at TIMESTAMPTZ NOT NULL,
    delivery_minutes INTEGER,
    dataset_run_id UUID NOT NULL
);

CREATE TABLE IF NOT EXISTS qc_order_items (
    order_item_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES qc_orders(order_id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES qc_products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10,2) NOT NULL CHECK (unit_price > 0),
    line_total NUMERIC(12,2) NOT NULL CHECK (line_total >= 0)
);

CREATE TABLE IF NOT EXISTS qc_payments (
    payment_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES qc_orders(order_id) ON DELETE CASCADE,
    payment_method TEXT NOT NULL,
    payment_status TEXT NOT NULL CHECK (payment_status IN ('SUCCESS','FAILED','REFUNDED','PENDING')),
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    paid_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS qc_order_events (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES qc_orders(order_id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_qc_orders_ordered_at ON qc_orders(ordered_at);
CREATE INDEX IF NOT EXISTS idx_qc_orders_store_time ON qc_orders(store_id, ordered_at);
CREATE INDEX IF NOT EXISTS idx_qc_orders_customer ON qc_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_qc_items_order ON qc_order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_qc_events_order_time ON qc_order_events(order_id, event_time);
CREATE INDEX IF NOT EXISTS idx_qc_events_type_time ON qc_order_events(event_type, event_time);
