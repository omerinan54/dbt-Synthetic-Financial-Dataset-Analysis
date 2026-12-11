-- Aynı saat (step_hour) ve aynı tutar (amount) üzerinde gerçekleşen
-- TRANSFER ve CASH_OUT işlemlerini satır sayısını çoğaltmadan (fan-out olmadan) işaretler.
with stg as (
    select
        step_hour,
        tx_type,
        amount
    from {{ ref('stg_paysim__transactions') }}
    where tx_type in ('TRANSFER', 'CASH_OUT')
      and amount > 0
),

step_amount_summary as (
    select
        step_hour,
        amount,
        countif(tx_type = 'TRANSFER') as transfer_cnt_same_step_amt,
        countif(tx_type = 'CASH_OUT') as cashout_cnt_same_step_amt
    from stg
    group by step_hour, amount
)

select
    step_hour,
    amount,
    transfer_cnt_same_step_amt,
    cashout_cnt_same_step_amt,
    (transfer_cnt_same_step_amt > 0 and cashout_cnt_same_step_amt > 0) as has_transfer_cashout_pair
from step_amount_summary
