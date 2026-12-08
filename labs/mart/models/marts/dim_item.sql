select item_code, category, unit, list_price, supplier_code as primary_supplier_code
from {{ ref('stg_items') }}
