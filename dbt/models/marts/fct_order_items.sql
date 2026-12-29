select
    i.order_item_id,
    i.order_id,
    i.product_id,
    i.quantity,
    i.unit_price,
    i.line_total,
    o.store_id,
    cast(o.ordered_at as date) as order_date,
    o.order_status
from {{ ref('stg_order_items') }} i
join {{ ref('fct_orders') }} o using (order_id)
