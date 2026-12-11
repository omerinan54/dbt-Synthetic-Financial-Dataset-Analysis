{{
  config(
    materialized='table',
    cluster_by=["dest_account_type", "has_fraud_history"]
  )
}}

with tx as (
    select * from {{ ref('stg_paysim__transactions') }}
)

select
    dest_account_id,
    any_value(dest_account_type) as dest_account_type,
    count(*) as total_tx_count,
    count(distinct tx_type) as distinct_tx_types,
    sum(amount) as total_amount_received,
    avg(amount) as avg_amount_received,
    max(amount) as max_amount_received,
    countif(is_fraud) as fraud_tx_count,
    sum(case when is_fraud then amount else 0 end) as fraud_amount_received,
    countif(is_flagged_fraud) as flagged_tx_count,
    (countif(is_fraud) > 0) as has_fraud_history,
    min(step_hour) as first_seen_step,
    max(step_hour) as last_seen_step
from tx
group by dest_account_id
