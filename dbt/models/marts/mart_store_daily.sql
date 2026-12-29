select
    order_date,
    store_id,
    count(*) as orders_count,
    count(*) filter (where order_status = 'DELIVERED') as delivered_orders,
    count(*) filter (where order_status = 'CANCELLED') as cancelled_orders,
    sum(delivered_gmv)::numeric(14,2) as gmv,
    avg(delivery_minutes) filter (where order_status = 'DELIVERED' and delivery_minutes is not null)::numeric(8,2) as avg_delivery_minutes,
    count(distinct customer_id) as unique_customers,
    (count(*) filter (where order_status = 'CANCELLED')::numeric / nullif(count(*), 0))::numeric(8,4) as cancellation_rate
from {{ ref('fct_orders') }}
group by order_date, store_id
