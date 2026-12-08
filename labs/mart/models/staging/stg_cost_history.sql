select supplier_code, item_code, unit_cost, valid_from,
       coalesce(valid_to, timestamp '9999-12-31') as valid_to, is_current
from {{ source('src', 'cost_history') }}
