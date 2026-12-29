select
    o.order_id,
    o.customer_id,
    o.store_id,
    o.order_status,
    o.total_amount,
    o.ordered_at,
    cast(o.ordered_at as date) as order_date,
    o.delivery_minutes,
    o.dataset_run_id,
    case when o.order_status = 'DELIVERED' then o.total_amount else 0 end as delivered_gmv
from {{ ref('stg_orders') }} o
