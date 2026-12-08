-- Type 2 and pseudonymised: no contact field reaches the served layer.
select md5(customer_key || '|' || cast(valid_from as varchar)) as customer_sk,
       customer_key, customer_type, segment, region, district, valid_from, valid_to, is_current
from {{ ref('stg_customer_history') }}
