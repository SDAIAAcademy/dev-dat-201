-- The served table adds up to the fact.
select 'mart differs from fact' as problem
from (select sum(margin) m from {{ ref('mart_margin_monthly') }}) a,
     (select sum(margin) m from {{ ref('fct_order_line') }} where status = 'completed') b
where a.m <> b.m
