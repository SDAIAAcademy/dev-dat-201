-- The fact keeps every completed line and its revenue: no line lost, none doubled by a join.
select 'fact differs from staging' as problem
from (select count(*) n, sum(net_revenue) r from {{ ref('fct_order_line') }} where status = 'completed') f,
     (select count(*) n, sum(net_revenue) r from {{ ref('stg_order_lines') }} where status = 'completed') s
where f.n <> s.n or f.r <> s.r
