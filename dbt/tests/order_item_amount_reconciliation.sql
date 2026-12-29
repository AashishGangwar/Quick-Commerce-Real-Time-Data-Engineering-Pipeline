{{ config(severity='error') }}
select
    o.order_id
from {{ ref('fct_orders') }} o
join {{ ref('fct_order_items') }} i using (order_id)
group by o.order_id, o.total_amount
having abs(o.total_amount - sum(i.line_total)) > 0.01
