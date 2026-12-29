select
    order_date,
    category,
    count(distinct order_id) as orders_count,
    sum(quantity) as units_sold,
    sum(line_total)::numeric(14,2) as gross_item_sales,
    count(distinct store_id) as active_stores
from {{ ref('fct_order_items') }} i
join {{ ref('dim_products') }} p using (product_id)
where order_status = 'DELIVERED'
group by order_date, category
