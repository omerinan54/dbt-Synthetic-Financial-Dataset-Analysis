# PaySim Financial Fraud ELT Pipeline (BigQuery + dbt)

Bu proje, `PS_20174392719_1491204439457_log.csv` (`6,362,620` satır) veri setini aracı (Fivetran vb.) kullanmadan doğrudan **Google BigQuery**'ye yükleyip **dbt (`dbt-bigquery`)** ile dönüştürmek için hazırlanmıştır.

## Proje Yapısı

```text
.
├── PS_20174392719_1491204439457_log.csv   # Ham veri (git dışı)
├── scripts/
│   ├── raw_transactions_schema.json       # BigQuery ham tablo şeması
│   ├── prepare_csv_for_bq.py              # CSV gzip sıkıştırma / 80 MB parçalama
│   └── load_to_bigquery.ps1               # BigQuery yükleme otomasyonu
└── paysim_dbt/
    ├── dbt_project.yml
    ├── profiles.yml.example
    └── models/
        ├── staging/
        │   ├── _sources.yml
        │   ├── _stg_paysim.yml
        │   └── stg_paysim__transactions.sql
        ├── intermediate/
        │   ├── int_paysim__transactions_enriched.sql
        │   └── int_paysim__transfer_cashout_flow.sql
        └── marts/
            ├── _marts_paysim.yml
            ├── fct_transactions.sql
            ├── dim_dest_accounts.sql
            ├── mart_fraud_hourly_summary.sql
            └── mart_rule_vs_actual_summary.sql
```

---

## Adım 1: Google Cloud & BigQuery Kimlik Doğrulaması

Sisteminizde `gcloud` ve `bq` kurulu. Önce giriş yapıp projenizi seçin:

```powershell
gcloud auth login
gcloud auth application-default login
gcloud config set project YOUR_GCP_PROJECT_ID
$env:GCP_PROJECT_ID = "YOUR_GCP_PROJECT_ID"
```

> **Not:** BigQuery Sandbox (kredi kartı olmadan ücretsiz) kullanıyorsanız Cloud Storage (GCS) erişiminiz olmayabilir. Aşağıdaki **Seçenek A** GCS olmadan doğrudan parçalı yükleme yapar ve Sandbox'ta çalışır.

---

## Adım 2: Veriyi BigQuery'ye Yükleme

### Seçenek A — GCS Olmadan (BigQuery Sandbox Uyumlu)
`493.5 MB` CSV'yi 80 MB'lık parçalara bölüp sırayla `raw_paysim.transactions` tablosuna yükler:

```powershell
.\scripts\load_to_bigquery.ps1 -ProjectId "YOUR_GCP_PROJECT_ID" -Location "EU"
```

### Seçenek B — GCS Üzerinden (Hızlı Tek Seferlik Yükleme)
Dosyayı `.csv.gz` (~130 MB) olarak sıkıştırıp GCS bucket'ınıza yükler ve tek `bq load` komutuyla aktarır:

```powershell
.\scripts\load_to_bigquery.ps1 -ProjectId "YOUR_GCP_PROJECT_ID" -Location "EU" -GcsBucket "YOUR_BUCKET_NAME"
```

---

## Adım 3: `dbt-bigquery` Kurulumu (Önemli Python Sürüm Notu)

`dbt-bigquery` şu anda **Python 3.10 – 3.12** sürümlerini tam desteklemektedir (Python 3.15 desteklenmez). Sisteminizde Python 3.12 ile sanal ortam açın:

```powershell
# Python 3.12 kurulu değilse: winget install Python.Python.3.12
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install dbt-bigquery
```

Ardından profil dosyasını oluşturun:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.dbt"
Copy-Item .\paysim_dbt\profiles.yml.example "$env:USERPROFILE\.dbt\profiles.yml"
```

`~/.dbt/profiles.yml` içindeki `location` değerinin yükleme yaptığınız BigQuery bölgesiyle (`EU` veya `US`) aynı olduğundan emin olun.

---

## Adım 4: dbt Modellerini ve Testleri Çalıştırma

```powershell
cd paysim_dbt
$env:GCP_PROJECT_ID = "YOUR_GCP_PROJECT_ID"

dbt debug
dbt run
dbt test
dbt docs generate
dbt docs serve
```

## Üretilen Ana Tablolar

| Katman | Model | Açıklama |
| :--- | :--- | :--- |
| Staging | `stg_paysim__transactions` | Deterministik `transaction_id`, `NUMERIC` tutar/bakiye tipleri, `sim_day` partition. |
| Mart | `fct_transactions` | Bakiye hataları (`error_balance_orig/dest`), hesap sıfırlama sinyali ve `TRANSFER`–`CASH_OUT` eşleşme bayrakları eklenmiş ana işlem tablosu. |
| Mart | `dim_dest_accounts` | Alıcı hesap (`nameDest`) bazlı hacim, frekans ve dolandırıcılık geçmişi. |
| Mart | `mart_fraud_hourly_summary` | Saatlik (`step_hour`) ve zaman dilimi (`time_of_day_bucket`) bazlı hacim, fraud oranı ve kural motoru yakalama performansı. |
| Mart | `mart_rule_vs_actual_summary` | Eski kural bayrağı (`is_flagged_fraud`) ile gerçek fraud (`is_fraud`) kıyaslama matrisi. |
| Mart | `mart_amount_distribution` | Power BI için tutar bantları (`amount_bucket`) bazında işlem ve fraud dağılımı. |
| Mart | `mart_risk_signals_summary` | Power BI için bakiye mutabakatı ve risk göstergeleri özet tablosu. |
| Mart | `mart_top_risk_dest_accounts` | Power BI için yalnızca riskli / yüksek frekanslı (`>=20`) alıcı hesaplar alt kümesi. |

---

## Adım 5: İstatistiksel Hipotez Testleri (dbt Sonrası)

`dbt run` tamamlandıktan sonra `scripts/run_hypothesis_tests.py` ile BigQuery mart tabloları üzerinden Hipotez 1, 2 ve 3'ü çalıştırabilirsiniz:

```powershell
pip install google-cloud-bigquery pandas numpy scipy db-dtypes
python .\scripts\run_hypothesis_tests.py --project-id "astute-solstice-419415" --mart-dataset "dbt_paysim_dev_mart_paysim"
```
