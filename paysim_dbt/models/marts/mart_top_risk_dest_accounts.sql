{{
  config(
    materialized='table',
    cluster_by=["has_fraud_history", "dest_account_type"]
  )
}}

-- Power BI Sayfa 05 için 2.72M alıcı hesap yerine yalnızca fraud geçmişi olan veya
-- yüksek işlem sıklığına (>= 20 işlem) sahip riskli alıcı hesapları içerir.

select
    dest_account_id,
    dest_account_type,
    total_tx_count,
    distinct_tx_types,
    total_amount_received,
    avg_amount_received,
    max_amount_received,
    fraud_tx_count,
    fraud_amount_received,
    flagged_tx_count,
    has_fraud_history,
    first_seen_step,
    last_seen_step
from {{ ref('dim_dest_accounts') }}
where has_fraud_history = true
   or total_tx_count >= 20
