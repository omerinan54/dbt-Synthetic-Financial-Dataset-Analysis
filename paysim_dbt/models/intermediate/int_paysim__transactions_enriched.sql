-- Bakiye mutabakatı ve PaySim simülatörü kaynaklı davranışsal bayrakları hesaplar.
with stg as (
    select * from {{ ref('stg_paysim__transactions') }}
),

with_expected_balances as (
    select
        *,
        case
            when tx_type = 'CASH_IN' then old_balance_orig + amount
            else old_balance_orig - amount
        end as expected_new_balance_orig,

        case
            when dest_account_type = 'M' then cast(null as numeric)
            when tx_type = 'CASH_IN' then old_balance_dest - amount
            else old_balance_dest + amount
        end as expected_new_balance_dest
    from stg
),

enriched as (
    select
        transaction_id,
        step_hour,
        sim_day,
        sim_day_of_week,
        sim_hour_of_day,
        time_of_day_bucket,
        time_of_day_sort_order,
        tx_type,
        amount,
        amount_bucket,
        amount_bucket_sort_order,
        orig_account_id,
        orig_account_type,
        old_balance_orig,
        new_balance_orig,
        expected_new_balance_orig,
        new_balance_orig - expected_new_balance_orig as error_balance_orig,

        dest_account_id,
        dest_account_type,
        old_balance_dest,
        new_balance_dest,
        expected_new_balance_dest,
        case
            when dest_account_type = 'M' then cast(null as numeric)
            else new_balance_dest - expected_new_balance_dest
        end as error_balance_dest,

        is_fraud,
        is_flagged_fraud,

        -- PaySim'de fraud işlemlerinin %97.5'inde görülen gönderen hesabın sıfırlanması sinyali
        (
            amount > 0
            and abs(old_balance_orig - amount) <= cast({{ var('balance_tolerance') }} as numeric)
            and new_balance_orig = 0
        ) as is_orig_balance_drained,

        -- Müşteri alıcı bakiyesinin işlem sonrası 0 kalması (fraud TRANSFER'larda sık görülür)
        (
            dest_account_type = 'C'
            and amount > 0
            and old_balance_dest = 0
            and new_balance_dest = 0
        ) as is_dest_balance_unchanged_zero,

        (
            amount > 0
            and old_balance_orig = 0
            and new_balance_orig = 0
        ) as is_orig_balance_unchanged_zero,

        (amount = 0) as is_zero_amount_tx,
        (tx_type in ('TRANSFER', 'CASH_OUT')) as is_high_risk_tx_type,
        (tx_type = 'TRANSFER' and amount > cast({{ var('flagged_transfer_threshold') }} as numeric)) as exceeds_rule_threshold
    from with_expected_balances
)

select * from enriched
