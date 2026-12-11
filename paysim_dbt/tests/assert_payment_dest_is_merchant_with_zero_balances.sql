-- İş kuralı testi: PAYMENT işlemleri yalnızca M (Merchant) alıcılarına yapılabilir
-- ve PaySim simülatöründe işyeri bakiyeleri daima 0.0 olarak kaydedilir.
select
    transaction_id,
    tx_type,
    dest_account_type,
    old_balance_dest,
    new_balance_dest
from {{ ref('stg_paysim__transactions') }}
where tx_type = 'PAYMENT'
  and (
      dest_account_type != 'M'
      or old_balance_dest != 0
      or new_balance_dest != 0
  )
