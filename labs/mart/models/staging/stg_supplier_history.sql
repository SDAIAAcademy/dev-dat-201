select supplier_code, region, payment_terms_days, tier, valid_from,
       coalesce(valid_to, timestamp '9999-12-31') as valid_to, is_current
from {{ source('src', 'supplier_history') }}
