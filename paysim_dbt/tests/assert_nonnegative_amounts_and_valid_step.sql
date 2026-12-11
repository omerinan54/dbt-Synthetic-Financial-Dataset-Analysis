-- Alan doğrulama testi: tutar negatif olamaz ve simülasyon adımı 1-743 aralığında olmalıdır.
select
    transaction_id,
    step_hour,
    amount
from {{ ref('stg_paysim__transactions') }}
where amount < 0
   or step_hour < 1
   or step_hour > 743
