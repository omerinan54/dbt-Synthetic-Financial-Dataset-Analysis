# 🛡️ PaySim Finansal Dolandırıcılık Analizi, dbt Veri Ambarı & Erken Uyarı Platformu

![Google BigQuery](https://img.shields.io/badge/Google_BigQuery-4285F4?style=for-the-badge&logo=googlebigquery&logoColor=white)
![dbt](https://img.shields.io/badge/dbt_Cloud-FF694B?style=for-the-badge&logo=dbt&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![Scikit-learn](https://img.shields.io/badge/Scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-02569B?style=for-the-badge)
![XGBoost](https://img.shields.io/badge/XGBoost-EC4E20?style=for-the-badge)
![Power BI](https://img.shields.io/badge/Power_BI-F2C811?style=for-the-badge&logo=powerbi&logoColor=black)

> **Kaggle PaySim1 Synthetic Financial Dataset** verileri (**6.362.620 işlem**, **$1,14 trilyon hacim**, **743 saat / 31 gün**) kullanılarak; mobil para işlemlerindeki dolandırıcılık dinamiklerini istatistiksel hipotez testleriyle inceleyen, **Google BigQuery + dbt Cloud** ile uçtan uca katmanlı veri ambarı ve **45/45** veri kalitesi testi kuran, **LightGBM / XGBoost + SHAP** ile gerçek zamanlı dolandırıcılık tahmini gerçekleştiren ve tüm sonuçları **6 sayfalık Power BI** yönetici raporuna dönüştüren uçtan uca veri mühendisliği ve makine öğrenmesi projesi.

**Hazırlayan:** Ömer Faruk İnan  
**Veri Kaynağı:** [Kaggle — PaySim1 Synthetic Financial Datasets](https://www.kaggle.com/datasets/ealaxi/paysim1)

---

## 📑 İçindekiler
- [Proje Özeti & Temel Metrikler](#-proje-özeti--temel-metrikler)
- [Veri Mimarisi & Data Lineage](#-veri-mimarisi--data-lineage)
- [Kullanılan Teknolojiler](#-kullanılan-teknolojiler)
- [Hipotezler & Öne Çıkan Bulgular](#-hipotezler--öne-çıkan-bulgular)
  - [1. İşlem Türü ve Dolandırıcılık İlişkisi](#1-işlem-türü-ve-dolandırıcılık-ilişkisi-hipotez-1)
  - [2. İşlem Tutarı ve Dolandırıcılık İlişkisi](#2-işlem-tutarı-ve-dolandırıcılık-ilişkisi-hipotez-2)
  - [3. İşlem Zamanı ve Gece Risk Sıçraması](#3-işlem-zamanı-ve-gece-risk-sıçraması-hipotez-3)
  - [4. Hesap Davranışları & Simülatör Anomalileri](#4-hesap-davranışları--simülatör-anomalileri)
- [Makine Öğrenmesi Modelleri & SHAP Açıklanabilirliği](#-makine-öğrenmesi-model-kıyaslaması--shap-açıklanabilirliği)
- [Power BI Dashboard Görselleri](#-power-bi-dashboard-görselleri)
- [Proje Klasör Yapısı](#-proje-klasör-yapısı)
- [Kurulum ve Çalıştırma](#-kurulum-ve-çalıştırma)
- [İletişim](#-İletişim)

---

## 🎯 Proje Özeti & Temel Metrikler

| Metrik | Değer |
| :--- | :--- |
| **Toplam İncelenen İşlem** | `6.362.620` (`0` eksik değer) |
| **Toplam Finansal Hacim** | `$1,14 T` (`$1.144.392.944.759,76`) |
| **Simülasyon Zaman Aralığı** | `743` Saat (~`31` Gün · `step` 1–743) |
| **Toplam Dolandırıcılık (Fraud)** | `8.213` vaka (`%0,129` · `1 : 773,7` dengesizlik) |
| **Toplam Fraud Kaybı (Exposure)** | `$12,06 mlr` (`$12.056.415.427,84`) |
| **Eski Kural Motoru (`isFlaggedFraud`)** | `16 / 8.213` yakalandı (**`%0,19`**) · `$11,98 mlr` kaçırıldı |
| **dbt Modelleri & Kalite Testleri** | `10` Model (`staging → intermediate → marts`) · **`45 / 45 PASS`** |
| **Tekil Gönderen / Alıcı Hesap** | `6.353.307` Gönderen (`C`) · `2.722.362` Alıcı (`C` + `M`) |

---

## 🏗️ Veri Mimarisi & Data Lineage

### 1. Uçtan Uca ELT, ML & BI Pipeline Mimarisi
![Uçtan Uca Veri Mimarisi](assets/architecture_pipeline.png)

### 2. dbt & ML Veri Soy Ağacı (Data Lineage)
![dbt ve ML Veri Soy Ağacı](assets/dbt_data_lineage.png)

---

## 🛠️ Kullanılan Teknolojiler

- **Veri Ambarı & Bulut:** Google BigQuery (Range Partitioning & Clustering), Google Colab
- **Veri Dönüşümü & Kalite:** dbt Cloud (`dbt-bigquery`), Standard SQL (`45` otomatik veri sözleşmesi testi)
- **İstatistik & Veri İşleme:** Python, Pandas, NumPy, SciPy (`chi2_contingency`, `mannwhitneyu`, `ttest_ind`)
- **Makine Öğrenmesi & Açıklanabilirlik:** Scikit-learn, LightGBM, XGBoost, SHAP
- **İş Zekâsı & Raporlama:** Microsoft Power BI Desktop, DAX, Power Query (M)

---

## 🔍 Hipotezler & Öne Çıkan Bulgular

### 1. İşlem Türü ve Dolandırıcılık İlişkisi (Hipotez 1)
- **Yöntem:** Ki-Kare Bağımsızlık Testi (`Chi-Square Test of Independence`)
- **Bulgu:** Dolandırıcılık vakaları **%100 oranında yalnızca iki işlem türünde** gerçekleşmektedir (`p < 0,05`, `H₀` reddedildi):
  - **`TRANSFER`:** `532.909` işlem · `4.097` fraud (**`%0,77`**) · **`$6,07 mlr`** kayıp
  - **`CASH_OUT`:** `2.237.500` işlem · `4.116` fraud (**`%0,18`**) · **`$5,99 mlr`** kayıp
  - **`PAYMENT` (`2.151.495`), `CASH_IN` (`1.399.284`), `DEBIT` (`41.432`):** **`0` fraud (`%0,00`)**
- **İş Değeri:** Fraud tarama ve ML kaynakları yalnızca `TRANSFER` ve `CASH_OUT` kanallarına (%43,5 trafik) odaklanarak işlem maliyetini yarıdan fazla düşürebilir.

### 2. İşlem Tutarı ve Dolandırıcılık İlişkisi (Hipotez 2)
- **Yöntem:** Mann-Whitney U Testi ve Welch t-testi (ham & `log1p(amount)` dönüşümü)
- **Bulgu:** Fraud işlemlerinin tutar dağılımı normal işlemlerden istatistiksel olarak anlamlı biçimde yüksektir (`p < 0,05`, `H₀` reddedildi):
  - **Fraud Medyan Tutarı:** `441.423` (Ortalama: `$1,47 M` · Maksimum tavan: `$10,00 M`, `287` vaka)
  - **Normal Medyan Tutarı:** `74.685` (Ortalama: `$178,20 B` · Maksimum: `$92,45 M`)
  - **Tutar Yoğunlaşması:** `$12,06 mlr` toplam fraud kaybının **`$10,46 mlr` (%86,8)** kısmı yalnızca **`1M – 10M`** tutar bandında (`%2,11` risk oranı) gerçekleşmektedir.

### 3. İşlem Zamanı ve Gece Risk Sıçraması (Hipotez 3)
- **Yöntem:** 24 Saatlik & 4 Zaman Dilimli Ki-Kare Bağımsızlık Testi + Saatlik Oran Analizi
- **Bulgu:** Zaman dilimi ile fraud olasılığı arasında güçlü bir ilişki vardır (`p < 0,05`, `H₀` reddedildi):
  - **`00:00 – 05:59` (Gece):** Toplam hacim yalnızca `44.438` işlem olmasına rağmen `2.054` fraud gerçekleşmiştir → **Risk Oranı: `%4,62`** (saat `03:00–04:00` arasında **`%22,08 – %22,30`** seviyesine çıkar!).
  - **`06:00 – 23:59` (Gündüz & Akşam):** Yoğun normal trafik nedeniyle fraud oranı yalnızca **`%0,07 – %0,12`** bandında kalır.
- **Neden?** Dolandırıcılar günün her saatinde neredeyse sabit hızda (`~11` vaka/saat) saldırı yaparken normal müşteri trafiği gece keskin biçimde düştüğü için risk yoğunluğu **~40–60 kat** artmaktadır.

### 4. Hesap Davranışları & Simülatör Anomalileri
- **Hesap Sıfırlanma Sinyali (`is_orig_balance_drained`):** Fraud işlemlerinin **`%97,50`’sinde (`8.008 / 8.213`)** gönderen hesap bakiyesi işlem tutarına kuruşu kuruşuna eşit olup `0,0` olur (normal `6,35M` işlemde yalnızca `3` kez).
- **Alıcı Bakiyesi Güncellenmemesi:** Fraud `TRANSFER` işlemlerinin **`%99,29`’unda (`4.068 / 4.097`)** `amount > 0` olmasına rağmen alıcı bakiyesi `0,0` kalır.
- **Eşleşen Çiftler & Graf Kısıtı:** Fraud işlemlerinin **`%99,27`’si (`8.153 / 8.213`)** aynı `(step_hour, amount)` üzerinde `TRANSFER`–`CASH_OUT` çifti oluşturur; ancak hedef ve kaynak ID’ler arasında örtüşme **`0`** olduğu için çok adımlı hesap grafı (GNN) yerine işlem ve alıcı (`nameDest`) yoğunluğu özellikleri tercih edilmiştir.

---

## 🤖 Makine Öğrenmesi Model Kıyaslaması & SHAP Açıklanabilirliği

Modeller, veri sızıntısını önlemek amacıyla **yalnızca `TRANSFER` + `CASH_OUT` (`2.770.409` satır)** üzerinde ve **`step_hour` tabanlı zamansal bölme** ile eğitilmiştir:
- **Train:** `step_hour <= 480` (`2.636.255` satır · `5.349` fraud)
- **Validation (Eşik & Early Stopping — F2 Optimizasyonu):** `481 – 600` (`90.604` satır · `1.264` fraud)
- **Test (Hold-out):** `601 – 720` (`43.278` satır · `1.328` fraud) *(Gün 31 yalnızca fraud içerdiği için hariç tutulmuştur)*

### 3 Kademeli Ablation & Model Performans Tablosu (Test Seti)

| Model | Senaryo | PR-AUC | ROC-AUC | Precision | Recall | TP / FP / FN | Kurtarılan `$` (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`0. Eski Kural (isFlaggedFraud)`** | Statik Kural Baseline | `0,034` | `0,502` | `%100,00` | `%0,38` | `5 / 0 / 1.323` | **`%0,88`** (`$19,55 M`) |
| **`1. Behavioral-Only LightGBM`** | **Oran/Eşitlik İpucu Olmadan** | **`0,779`** | **`0,987`** | `%67,95` | `%86,07` | `1.143 / 539 / 185` | **`%99,09`** (`$2,19 mlr`) |
| **`2. Pre-Tx LogisticRegression`** | İşlem Öncesi Tam Özellik | `1,000` | `1,000` | `%100,00` | `%99,92` | `1.327 / 0 / 1` | **`%100,00`** (`$2,21 mlr`) |
| **`3. Pre-Tx LightGBM`** | İşlem Öncesi Tam Özellik | `0,999` | `0,999` | `%100,00` | `%99,77` | `1.325 / 0 / 3` | **`%99,08`** (`$2,19 mlr`) |
| **`4. Pre-Tx XGBoost`** | İşlem Öncesi Tam Özellik | `0,999` | `0,999` | `%100,00` | `%99,92` | `1.327 / 0 / 1` | **`%99,98`** (`$2,21 mlr`) |
| **`5. Full-Feature LightGBM`** | İşlem Sonrası Bakiye Dahil | `1,000` | `1,000` | `%100,00` | `%99,92` | `1.327 / 0 / 1` | **`%99,98`** (`$2,21 mlr`) |

### SHAP Açıklanabilirlik & Ablation Bulgusu
- **Neden İki Ayrı Senaryo?** `Pre-Tx` modellerinde SHAP analizi, kararın neredeyse tamamen PaySim’in **`Tam Bakiye Çekim Talebi (is_exact_balance_request)`** kalıbından geldiğini göstermiştir.
- **Gerçekçi Davranışsal Başarı (`Behavioral-Only LightGBM`):** Bu simülatör kısayolu gizlendiğinde dahi model **`Gönderen Eski Bakiye (1,79)`**, **`İşlem Tutarı (1,24)`**, **`Günün Saati (0,28)`** ve **`TRANSFER İşlemi mi (0,19)`** özelliklerini öğrenerek `PR-AUC 0,779` ile toplam parasal kaybın **`%99,09`**’unu kurtarmış; test setindeki `1.328` fraud’un **`1.318`** tanesini `Kritik (>= %90)` risk bandına ayırmıştır.

---

## 📊 Power BI Dashboard Görselleri

BigQuery Gold Mart tablolarına (`Import Mode`) bağlanan, özel kurumsal şablon ([paysim_canvas_bg.png](powerbi/paysim_canvas_bg.png)) ve tema ([paysim_light_theme.json](powerbi/paysim_light_theme.json)) ile tasarlanmış **6 sayfalık interaktif Power BI raporu**:

### ⭐ Öne Çıkan Sayfalar

**01 — Executive Overview (Yönetici Özeti & Kural Motoru Performansı)**
![Executive Overview](assets/assets01_executive_overview.png)

**04 — Time Intelligence (24 Saatlik Gece Risk Sıçraması & 31 Günlük Trend)**
![Time Intelligence](assets/assets04_time_intelligence.png)

**06 — ML Fraud Prediction (Model Kıyaslama, Canlı SHAP & Risk Bantları)**
![ML Fraud Prediction](assets/assets06_ml_fraud_prediction.png)

<details>
<summary>📂 <b>Tüm Dashboard Sayfalarını Görüntülemek İçin Tıklayın (02, 03, 05)</b></summary>

<br>

| Sayfa 02: Transaction Analysis | Sayfa 03: Fraud Analysis |
| :---: | :---: |
| ![Transaction Analysis](assets/assets02_transaction_analysis.png) | ![Fraud Analysis](assets/assets03_fraud_analysis.png) |

| Sayfa 05: Account & Risk Analysis |
| :---: |
| ![Account & Risk Analysis](assets/assets05_account_risk_analysis.png) |

</details>

---

## 📁 Proje Klasör Yapısı

```text
├── paysim_dbt/
│   ├── dbt_project.yml                          # dbt proje konfigürasyonu & değişkenler
│   ├── profiles.yml.example                     # BigQuery bağlantı profil şablonu
│   ├── models/
│   │   ├── staging/                             # _sources.yml, _stg_paysim.yml, stg_paysim__transactions.sql
│   │   ├── intermediate/                        # int_paysim__transactions_enriched.sql, int_paysim__transfer_cashout_flow.sql
│   │   └── marts/                               # fct_transactions, dim_dest_accounts ve 5 mart_*.sql
│   └── tests/                                   # 3 özel iş kuralı veri sözleşmesi testi
├── scripts/
│   ├── Synthetic_Financial_Dataset_betimsel_istatistikler_ve_Korelasyon_Testleri.ipynb  # BigQuery yükleme, betimsel istatistikler & H1-H3 testleri
│   └── colab_fraud_prediction_model.ipynb                                               # ML benchmark (LightGBM/XGBoost/LR), SHAP & BigQuery export
├── powerbi/
│   ├── Synthetic Financial Dataset Analysis.pbix # 6 sayfalık Power BI Desktop raporu
│   ├── paysim_canvas_bg.png                      # 1920x1080 kurumsal tuval arka plan şablonu
│   ├── paysim_light_theme.json                   # Power BI açık tema JSON
│   └── paysim_dark_theme.json                    # Power BI koyu tema JSON
├── assets/
│   ├── architecture_pipeline.png                # Uçtan uca mimari diyagramı
│   ├── dbt_data_lineage.png                     # dbt & ML veri soy ağacı diyagramı
│   └── 01..06_*.png                             # Power BI 6 sayfa ekran görüntüleri
└── README.md
```

---

## ⚙️ Kurulum ve Çalıştırma

1. **Repoyu klonlayın:**
   ```bash
   git clone https://github.com/omerinan54/dbt-Synthetic-Financial-Dataset-Analysis.git
   cd dbt-Synthetic-Financial-Dataset-Analysis
   ```

2. **Veri Yükleme, Betimsel İstatistikler & Hipotez Testleri:**
   - [Kaggle PaySim1](https://www.kaggle.com/datasets/ealaxi/paysim1) veri setini `scripts/Synthetic_Financial_Dataset_betimsel_istatistikler_ve_Korelasyon_Testleri.ipynb` notebook’u üzerinden Google Colab ile BigQuery `raw_paysim.transactions` tablosuna aktarın; dbt sonrası aynı notebook ile betimsel istatistikleri ve Ki-Kare / Mann-Whitney U / Welch t-testlerini çalıştırın.

3. **dbt Dönüşümlerini ve Testleri Çalıştırın:**
   - dbt Cloud (Project subdirectory: `paysim_dbt`) veya lokal `dbt-bigquery` (Python 3.10–3.12) üzerinden:
     ```bash
     dbt debug
     dbt run
     dbt test
     ```

4. **ML Modeli & Power BI Raporu:**
   - `scripts/colab_fraud_prediction_model.ipynb` notebook’unu çalıştırarak `mart_ml_*` tablolarını BigQuery’ye aktarın.
   - `powerbi/Synthetic Financial Dataset Analysis.pbix` dosyasını **Power BI Desktop** ile açıp `Verileri Yenile` diyerek tüm 6 sayfayı görüntüleyin.

---

## 👤 İletişim

- **Ömer Faruk İnan** — [Portfolio](https://omerinan54.github.io/) · [GitHub](https://github.com/omerinan54) · [LinkedIn](https://www.linkedin.com/in/omerfarukinan)
