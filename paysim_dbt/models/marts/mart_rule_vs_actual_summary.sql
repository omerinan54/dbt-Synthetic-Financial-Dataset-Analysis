{{
  config(
    materialized='table'
  )
}}

with fct as (
    select * from {{ ref('fct_transactions') }}
)

select
    tx_type,
    is_fraud,
    is_flagged_fraud,
    case
        when is_fraud and is_flagged_fraud then 'TP (Rule Caught Fraud)'
        when is_fraud and not is_flagged_fraud then 'FN (Rule Missed Fraud)'
        when not is_fraud and is_flagged_fraud then 'FP (False Alarm)'
        else 'TN (Normal Cleared)'
    end as rule_evaluation_bucket,
    count(*) as tx_count,
    sum(amount) as total_amount,
    avg(amount) as avg_amount,
    max(amount) as max_amount
from fct
group by
    tx_type,
    is_fraud,
    is_flagged_fraud
