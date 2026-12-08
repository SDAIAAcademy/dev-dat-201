-- A compatible change (Lab 3.3 stretch): every promised column unchanged, one column added.
select month, branch_code,
       count(*)                                    as lines,
       sum(net_revenue)                            as net_revenue,
       sum(cost)                                   as cost,
       sum(margin)                                 as margin,
       round(100.0 * sum(margin) / sum(net_revenue), 2) as margin_pct,
       cast(round(sum(net_revenue) / count(*), 2) as decimal(18, 2)) as revenue_per_line
from {{ ref('fct_order_line') }}
where status = 'completed'
group by month, branch_code
