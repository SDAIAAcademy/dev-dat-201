-- One row per order line: the latest version wins; re-sent copies collapse into it.
with ranked as (
    select *,
           row_number() over (partition by order_id, line_no
                              order by updated_at desc, extracted_at desc) as rn
    from {{ source('src', 'order_lines_versions') }}
)
select
    order_id || '-' || line_no                                    as order_line_id,
    order_id, line_no, order_date, branch_code, customer_key, item_code, status,
    qty, unit_price, discount_pct,
    cast(round(qty * unit_price * (100 - discount_pct) * 0.01, 2) as decimal(18, 2)) as net_revenue,
    updated_at
from ranked
where rn = 1
