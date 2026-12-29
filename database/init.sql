CREATE TABLE orders (
 order_id UUID PRIMARY KEY, customer_id VARCHAR(40) NOT NULL,
 store_id VARCHAR(40) NOT NULL, order_status VARCHAR(30) NOT NULL,
 total_amount NUMERIC(12,2) NOT NULL CHECK(total_amount >= 0),
 created_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE processed_events (
 event_id UUID PRIMARY KEY, event_type VARCHAR(50) NOT NULL,
 order_id UUID, event_time TIMESTAMPTZ NOT NULL,
 processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), payload JSONB NOT NULL
);
CREATE INDEX idx_orders_created_at ON orders(created_at);
