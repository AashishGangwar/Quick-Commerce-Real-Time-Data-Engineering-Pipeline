select
    customer_id,
    full_name,
    email,
    city,
    signup_at
from {{ source('operational', 'qc_customers') }}
