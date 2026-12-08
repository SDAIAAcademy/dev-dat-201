-- What the finance lead asked for: completed lines only, by month and branch.
select month, branch_code,
       count(*)                                    as lines,
       sum(net_revenue)                            as net_revenue,
       sum(cost)                                   as cost,
       sum(margin)                                 as margin,
       round(100.0 * sum(margin) / sum(net_revenue), 2) as margin_pct
from {{ ref('fct_order_line') }}
where status = 'completed'
group by month, branch_code
