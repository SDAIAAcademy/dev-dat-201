-- Grain: one row per order line (its latest version).
-- Cost: the primary supplier's cost valid on the order date, never today's price list.
with lines as (
    select l.*, i.supplier_code
    from {{ ref('stg_order_lines') }} l
    join {{ ref('stg_items') }} i using (item_code)
)
select
    l.order_line_id, l.order_id, l.line_no, l.order_date,
    strftime(l.order_date, '%Y-%m')                              as month,
    l.branch_code, l.item_code, l.supplier_code, l.status,
    s.supplier_sk, c.customer_sk,
    l.qty, l.unit_price, l.discount_pct, l.net_revenue,
    k.unit_cost,
    cast(l.qty * k.unit_cost as decimal(18, 2))                  as cost,
    cast(l.net_revenue - l.qty * k.unit_cost as decimal(18, 2))  as margin
from lines l
left join {{ ref('stg_cost_history') }} k
       on k.supplier_code = l.supplier_code and k.item_code = l.item_code
      and l.order_date >= k.valid_from and l.order_date < k.valid_to
left join {{ ref('dim_supplier') }} s
       on s.supplier_code = l.supplier_code
      and l.order_date >= s.valid_from and l.order_date < s.valid_to
left join {{ ref('dim_customer') }} c
       on c.customer_key = l.customer_key
      and l.order_date >= c.valid_from and l.order_date < c.valid_to
