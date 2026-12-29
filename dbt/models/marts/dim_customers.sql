select
    customer_id,
    full_name,
    email,
    city as customer_city,
    signup_at
from {{ ref('stg_customers') }}
