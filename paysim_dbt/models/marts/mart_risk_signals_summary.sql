{{
  config(
    materialized='table'
  )
}}

-- Power BI Sayfa 05 (Account & Risk Analysis) için bakiye mutabakatı ve
-- simülatör risk sinyalleri özet tablosu (6.36M satırı Import etmeden anlık görselleştirme).

with fct as (
    select * from {{ ref('fct_transactions') }}
)

select
    tx_type,
    dest_account_type,
    is_fraud,
    is_flagged_fraud,
    is_orig_balance_drained,
    is_dest_balance_unchanged_zero,
    is_orig_balance_unchanged_zero,
    is_zero_amount_tx,
    has_same_step_amount_pair,
    count(*) as tx_count,
    sum(amount) as total_amount,
    avg(error_balance_orig) as avg_error_balance_orig,
    avg(error_balance_dest) as avg_error_balance_dest,
    sum(abs(error_balance_orig)) as sum_abs_error_balance_orig,
    sum(abs(coalesce(error_balance_dest, 0))) as sum_abs_error_balance_dest
from fct
group by
    tx_type,
    dest_account_type,
    is_fraud,
    is_flagged_fraud,
    is_orig_balance_drained,
    is_dest_balance_unchanged_zero,
    is_orig_balance_unchanged_zero,
    is_zero_amount_tx,
    has_same_step_amount_pair
