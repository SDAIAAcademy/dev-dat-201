-- Producer's change, proposed for the next release (a file outside the dbt project, for Lab 3.3).
-- "Dashboards want a real date and a shorter name: month becomes the first day of the month,
--  net_revenue becomes revenue."
select cast(date_trunc('month', min(order_date)) as date)      as month,
       branch_code,
       count(*)                                    as lines,
       sum(net_revenue)                            as revenue,
       sum(cost)                                   as cost,
       sum(margin)                                 as margin,
       round(100.0 * sum(margin) / sum(net_revenue), 2) as margin_pct
from {{ ref('fct_order_line') }}
where status = 'completed'
group by strftime(order_date, '%Y-%m'), branch_code
