select item_code, category, unit, list_price, primary_supplier as supplier_code
from {{ source('src', 'items') }}
