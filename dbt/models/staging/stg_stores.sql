select
    store_id,
    store_name,
    city,
    region,
    opened_at
from {{ source('operational', 'qc_stores') }}
