select
    store_id,
    store_name,
    city as store_city,
    region,
    opened_at
from {{ ref('stg_stores') }}
