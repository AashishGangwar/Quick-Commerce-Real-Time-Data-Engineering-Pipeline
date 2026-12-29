select
    product_id,
    sku,
    product_name,
    category,
    unit_price,
    is_active
from {{ source('operational', 'qc_products') }}
