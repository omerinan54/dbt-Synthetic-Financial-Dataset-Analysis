{{
  config(
    materialized='table',
    partition_by={
      "field": "sim_day",
      "data_type": "int64",
      "range": {
        "start": 1,
        "end": 35,
        "interval": 1
      }
    },
    cluster_by=["tx_type", "is_fraud"]
  )
}}

with enriched as (
    select * from {{ ref('int_paysim__transactions_enriched') }}
),

flows as (
    select * from {{ ref('int_paysim__transfer_cashout_flow') }}
)

select
    e.transaction_id,
    e.step_hour,
    e.sim_day,
    e.sim_day_of_week,
    e.sim_hour_of_day,
    e.time_of_day_bucket,
    e.time_of_day_sort_order,
    e.tx_type,
    e.amount,
    e.amount_bucket,
    e.amount_bucket_sort_order,

    e.orig_account_id,
    e.orig_account_type,
    e.old_balance_orig,
    e.new_balance_orig,
    e.expected_new_balance_orig,
    e.error_balance_orig,

    e.dest_account_id,
    e.dest_account_type,
    e.old_balance_dest,
    e.new_balance_dest,
    e.expected_new_balance_dest,
    e.error_balance_dest,

    e.is_fraud,
    e.is_flagged_fraud,

    e.is_orig_balance_drained,
    e.is_dest_balance_unchanged_zero,
    e.is_orig_balance_unchanged_zero,
    e.is_zero_amount_tx,
    e.is_high_risk_tx_type,
    e.exceeds_rule_threshold,

    coalesce(f.has_transfer_cashout_pair, false) as has_same_step_amount_pair,
    coalesce(f.transfer_cnt_same_step_amt, 0) as same_step_amt_transfer_count,
    coalesce(f.cashout_cnt_same_step_amt, 0) as same_step_amt_cashout_count
from enriched as e
left join flows as f
    on e.step_hour = f.step_hour
   and e.amount = f.amount
   and e.tx_type in ('TRANSFER', 'CASH_OUT')
