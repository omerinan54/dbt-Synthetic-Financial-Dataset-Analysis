-- Veri sözleşmesi testi: PaySim veri setinde dolandırıcılık yalnızca TRANSFER ve CASH_OUT işlemlerinde görülür.
select
    transaction_id,
    tx_type,
    is_fraud
from {{ ref('fct_transactions') }}
where is_fraud = true
  and tx_type not in ('TRANSFER', 'CASH_OUT')
