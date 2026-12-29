select
    order_id,
    customer_id,
    store_id,
    order_status,
    total_amount,
    ordered_at,
    delivery_minutes,
    dataset_run_id
from {{ source('operational', 'qc_orders') }}
