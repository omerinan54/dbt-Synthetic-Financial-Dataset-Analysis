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

-- Staging tablosu: ham veride doğal primary key olmadığı için deterministik surrogate key üretir,
-- tutar/bakiye alanlarını kesin ondalık (NUMERIC) tipe çevirir ve simülasyon zamanını ayrıştırır.
-- BigQuery maliyeti ve performansı için sim_day üzerinden range-partitioned table olarak tutulur.

with source_data as (
    select
        step,
        type,
        amount,
        nameOrig,
        oldbalanceOrg,
        newbalanceOrig,
        nameDest,
        oldbalanceDest,
        newbalanceDest,
        isFraud,
        isFlaggedFraud
    from {{ source('raw_paysim', 'transactions') }}
),

numbered as (
    select
        *,
        row_number() over (
            partition by
                step,
                type,
                nameOrig,
                nameDest,
                cast(amount as string),
                cast(oldbalanceOrg as string),
                cast(newbalanceOrig as string),
                cast(oldbalanceDest as string),
                cast(newbalanceDest as string)
        ) as _dup_seq
    from source_data
),

staged as (
    select
        to_hex(
            md5(
                concat(
                    cast(step as string), '|',
                    type, '|',
                    nameOrig, '|',
                    nameDest, '|',
                    cast(amount as string), '|',
                    cast(oldbalanceOrg as string), '|',
                    cast(newbalanceOrig as string), '|',
                    cast(oldbalanceDest as string), '|',
                    cast(newbalanceDest as string), '|',
                    cast(_dup_seq as string)
                )
            )
        ) as transaction_id,

        cast(step as int64) as step_hour,
        cast(floor((step - 1) / 24) + 1 as int64) as sim_day,
        cast(mod(cast(floor((step - 1) / 24) as int64), 7) + 1 as int64) as sim_day_of_week,
        cast(mod(step - 1, 24) as int64) as sim_hour_of_day,

        case
            when mod(step - 1, 24) between 0 and 5 then '00-05 Gece'
            when mod(step - 1, 24) between 6 and 11 then '06-11 Sabah'
            when mod(step - 1, 24) between 12 and 17 then '12-17 Öğleden Sonra'
            else '18-23 Akşam'
        end as time_of_day_bucket,
        case
            when mod(step - 1, 24) between 0 and 5 then 1
            when mod(step - 1, 24) between 6 and 11 then 2
            when mod(step - 1, 24) between 12 and 17 then 3
            else 4
        end as time_of_day_sort_order,

        trim(type) as tx_type,
        cast(round(amount, 2) as numeric) as amount,
        case
            when amount < 1000 then '< 1K'
            when amount < 10000 then '1K - 10K'
            when amount < 100000 then '10K - 100K'
            when amount < 500000 then '100K - 500K'
            when amount < 1000000 then '500K - 1M'
            when amount <= 10000000 then '1M - 10M'
            else '> 10M'
        end as amount_bucket,
        case
            when amount < 1000 then 1
            when amount < 10000 then 2
            when amount < 100000 then 3
            when amount < 500000 then 4
            when amount < 1000000 then 5
            when amount <= 10000000 then 6
            else 7
        end as amount_bucket_sort_order,

        trim(nameOrig) as orig_account_id,
        substr(trim(nameOrig), 1, 1) as orig_account_type,
        cast(round(oldbalanceOrg, 2) as numeric) as old_balance_orig,
        cast(round(newbalanceOrig, 2) as numeric) as new_balance_orig,

        trim(nameDest) as dest_account_id,
        substr(trim(nameDest), 1, 1) as dest_account_type,
        cast(round(oldbalanceDest, 2) as numeric) as old_balance_dest,
        cast(round(newbalanceDest, 2) as numeric) as new_balance_dest,

        (isFraud = 1) as is_fraud,
        (isFlaggedFraud = 1) as is_flagged_fraud
    from numbered
)

select * from staged
