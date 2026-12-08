select customer_key, customer_type, segment, region, district, valid_from,
       coalesce(valid_to, date '9999-12-31') as valid_to, is_current
from {{ source('src', 'customer_history') }}
