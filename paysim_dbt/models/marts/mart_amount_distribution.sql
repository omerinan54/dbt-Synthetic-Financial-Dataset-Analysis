{{
  config(
    materialized='table'
  )
}}

-- Power BI Sayfa 02 (Transaction Analysis) ve Sayfa 03 (Fraud Analysis) için
-- tutar bantları bazında önceden toplulaştırılmış dağılım tablosu.

with fct as (
    select * from {{ ref('fct_transactions') }}
)

select
    tx_type,
    is_fraud,
    amount_bucket,
    amount_bucket_sort_order,
    count(*) as tx_count,
    sum(amount) as total_amount,
    avg(amount) as avg_amount,
    min(amount) as min_amount,
    max(amount) as max_amount,
    approx_quantiles(amount, 4)[offset(2)] as approx_median_amount
from fct
group by
    tx_type,
    is_fraud,
    amount_bucket,
    amount_bucket_sort_order
