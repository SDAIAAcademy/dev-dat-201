-- Type 2: one row per version of a supplier; the surrogate key names the version.
select md5(supplier_code || '|' || cast(valid_from as varchar)) as supplier_sk,
       supplier_code, region, payment_terms_days, tier, valid_from, valid_to, is_current
from {{ ref('stg_supplier_history') }}
