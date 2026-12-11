{{
  config(
    materialized='table',
    cluster_by=["tx_type"]
  )
}}

with fct as (
    select * from {{ ref('fct_transactions') }}
)

select
    step_hour,
    sim_day,
    sim_day_of_week,
    sim_hour_of_day,
    time_of_day_bucket,
    time_of_day_sort_order,
    tx_type,
    count(*) as tx_count,
    sum(amount) as total_amount,
    countif(is_fraud) as fraud_count,
    sum(case when is_fraud then amount else 0 end) as fraud_amount,
    countif(is_flagged_fraud) as flagged_count,
    sum(case when is_flagged_fraud then amount else 0 end) as flagged_amount,
    countif(is_orig_balance_drained) as drained_orig_count,
    safe_divide(countif(is_fraud), count(*)) as fraud_rate,
    safe_divide(countif(is_flagged_fraud), countif(is_fraud)) as rule_capture_rate
from fct
group by
    step_hour,
    sim_day,
    sim_day_of_week,
    sim_hour_of_day,
    time_of_day_bucket,
    time_of_day_sort_order,
    tx_type
