# PaySim Financial Fraud Analytics, ELT & ML Pipeline

End-to-end **Analytics Engineering, Statistical Hypothesis Testing, Machine Learning, and Executive BI** project built on the **PaySim Synthetic Financial Dataset** (`6,362,620` mobile money transactions, `$1.14T` total volume).

```text
Raw CSV (493.5 MB, 6.36M rows)
   │
   ▼  Google Colab (Python / BigQuery Load API)
Google BigQuery (raw_paysim.transactions)
   │
   ▼  dbt Cloud (10 models · 45 passing data tests · Partitioned & Clustered)
BigQuery Gold Marts (dbt_oinan_mart_paysim)
   ├──► Statistical Hypothesis Testing (Chi-Square · Mann-Whitney U · Welch t-test)
   ├──► ML Fraud Prediction & SHAP (LightGBM · XGBoost · Logistic Regression)
   └──► 6-Page Interactive Power BI Dashboard
```

---

## Key Findings & Impact

| Area | Key Result |
| :--- | :--- |
| **Dataset Scale & Imbalance** | `6,362,620` transactions across `743` hourly steps (~31 days); `8,213` frauds (`0.129%`, `1 : 773.7` imbalance) totaling **`$12.06B`** in exposure. |
| **Legacy Rule Failure** | Static threshold rule (`isFlaggedFraud`) catches only **`16 / 8,213` (`0.19%`)** frauds (`$77.79M`), missing **`99.81%` (`$11.98B`)**. |
| **Hypothesis 1 (Channel Risk)** | Chi-Square (`p < 0.05`): Fraud occurs exclusively in **`TRANSFER` (`0.77%`, `4,097` cases)** and **`CASH_OUT` (`0.18%`, `4,116` cases)**; `PAYMENT`, `CASH_IN`, `DEBIT` have `0` fraud. |
| **Hypothesis 2 (Amount Skew)** | Mann-Whitney U & Welch t-test (`p < 0.05`): Fraud median (`441,423`) is ~5.9× higher than normal median (`74,685`). |
| **Hypothesis 3 (Night Spike)** | Chi-Square (`p < 0.05`): Night hours **`00:00–05:59`** exhibit a **`4.62%` fraud rate (`2,054` cases)** vs `0.07%–0.12%` during `06:00–23:59`, peaking above `22%` at `03:00–04:00`. |
| **ML & Ablation Benchmark** | On temporal hold-out (`step_hour` 601–720, `43,278` rows, `1,328` frauds): Legacy rule saves **`0.88%`** of fraud amount; **Behavioral-Only LightGBM** (without simulator exact-balance shortcut) achieves **`0.779 PR-AUC`** and saves **`99.09%`** (`$2.19B`); **Pre-Tx XGBoost** achieves **`0.999 PR-AUC`** and saves **`99.98%`**. |

---

## Project Architecture

### 1. Data Ingestion (`scripts/`)
- [colab_load_to_bigquery.ipynb](scripts/colab_load_to_bigquery.ipynb): Loads the `493.5 MB` PaySim CSV directly into BigQuery `raw_paysim.transactions` using `google-cloud-bigquery` with explicit `FLOAT64`/`INT64` schema ([raw_transactions_schema.json](scripts/raw_transactions_schema.json)) to handle scientific notation (`1.0E7`).
- [prepare_csv_for_bq.py](scripts/prepare_csv_for_bq.py) & [load_to_bigquery.ps1](scripts/load_to_bigquery.ps1): Local CLI/Sandbox-compatible chunking (`80 MB` chunks) and GCS `.csv.gz` loader.

### 2. Transformation & Data Quality (`paysim_dbt/`)
- **Staging (`stg_paysim__transactions`):** Casts monetary columns to exact `NUMERIC`, generates deterministic surrogate `transaction_id` via `MD5 + ROW_NUMBER`, derives `sim_day`, `sim_hour_of_day`, `time_of_day_bucket`, and `amount_bucket`; materialized as `INT64` range-partitioned (`sim_day`) and clustered (`tx_type, is_fraud`) table.
- **Intermediate (`ephemeral`):** `int_paysim__transactions_enriched` (balance reconciliation errors `error_balance_orig/dest`, account-draining flags) and `int_paysim__transfer_cashout_flow` (`(step_hour, amount)` pairing).
- **Marts:** `fct_transactions`, `dim_dest_accounts`, `mart_fraud_hourly_summary`, `mart_rule_vs_actual_summary`, `mart_amount_distribution`, `mart_risk_signals_summary`, `mart_top_risk_dest_accounts`.
- **Tests (`45 / 45` passing):** Built-in `unique`, `not_null`, `accepted_values` (`quote: false` for `INT64`), plus 3 custom singular domain-contract tests in [paysim_dbt/tests/](paysim_dbt/tests/).

### 3. Statistical Analysis & Machine Learning (`scripts/`)
- [descriptive_stats.py](scripts/descriptive_stats.py): BigQuery-side descriptive statistics (`APPROX_QUANTILES`, skew, zero-rates).
- [run_hypothesis_tests.py](scripts/run_hypothesis_tests.py): Chi-Square + Cramér's V, Mann-Whitney U, and Welch t-test (raw & `log1p`).
- [colab_fraud_prediction_model.ipynb](scripts/colab_fraud_prediction_model.ipynb) & [train_fraud_model.py](scripts/train_fraud_model.py): Temporal train/val/test split (`step_hour` <=480 / 481–600 / 601–720) with `scale_pos_weight`, validation `F2`-threshold tuning, **SHAP** explainability, and BigQuery export (`mart_ml_model_comparison`, `mart_ml_shap_importance`, `mart_ml_test_predictions_summary`).

#### Test Set ML Benchmark (`step_hour` 601–720 · `43,278` `TRANSFER` + `CASH_OUT` · `1,328` Frauds)

| Model | Scenario | PR-AUC | ROC-AUC | Precision | Recall | TP / FP / FN | Amount Saved (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `0. Eski Kural (isFlaggedFraud)` | Rule Baseline | 0.034 | 0.502 | 100.0% | 0.38% | 5 / 0 / 1,323 | **0.88%** |
| `1. Behavioral-Only LightGBM` | No Balance-Drain Ratio | **0.779** | **0.987** | 67.95% | 86.07% | 1,143 / 539 / 185 | **99.09%** |
| `2. Pre-Tx LogisticRegression` | Pre-Transaction | 1.000 | 1.000 | 100.0% | 99.92% | 1,327 / 0 / 1 | **100.00%** |
| `3. Pre-Tx LightGBM` | Pre-Transaction | 0.999 | 0.999 | 100.0% | 99.77% | 1,325 / 0 / 3 | **99.08%** |
| `4. Pre-Tx XGBoost` | Pre-Transaction | 0.999 | 0.999 | 100.0% | 99.92% | 1,327 / 0 / 1 | **99.98%** |
| `5. Full-Feature LightGBM` | Post-Transaction | 1.000 | 1.000 | 100.0% | 99.92% | 1,327 / 0 / 1 | **99.98%** |

---

## 6-Page Power BI Dashboard (`powerbi/`)

Built on BigQuery Gold Marts (Import Mode) with custom canvas design ([paysim_canvas_bg.png](powerbi/paysim_canvas_bg.png)) and theme presets ([paysim_light_theme.json](powerbi/paysim_light_theme.json), [paysim_dark_theme.json](powerbi/paysim_dark_theme.json)):

1. **01 — Executive Overview:** Total volume (`$1.14T`), fraud exposure (`$12.06B`), legacy rule capture rate (`0.19%`), and confusion-matrix table.
2. **02 — Transaction Analysis:** Volume & count breakdown by `tx_type`, `amount_bucket` distribution, 100% stacked bucket share, and `C` vs `M` recipient split.
3. **03 — Fraud Analysis:** `TRANSFER` vs `CASH_OUT` risk matrix (Hypothesis 1), `$10.5B` concentration in `1M–10M`, and `99.27%` paired flow detection.
4. **04 — Time Intelligence:** Chronological 24-hour combo chart showing night-time risk spike (`4.62%` at `00–05`, `22.3%` at `04:00`) and 31-day trend (Hypothesis 3).
5. **05 — Account & Risk Analysis:** `97.50%` sender account-draining signature, balance reconciliation errors, and top risky destination accounts.
6. **06 — ML Fraud Prediction:** Model comparison, dynamic **SHAP** feature importance slicer (`Behavioral-Only` vs `Pre-Tx`), test metrics table, and risk-band distribution.

> **Tip for GitHub Showcase:** Export your 6 Power BI pages as PNG screenshots into `docs/images/` and embed them here so visitors can preview the dashboard directly in the repository.

---

## Tech Stack
- **Cloud & Warehouse:** Google BigQuery, Google Colab
- **Transformation & Testing:** dbt Cloud (`dbt-bigquery`), SQL (Standard SQL, Partitioning & Clustering)
- **Analytics & ML:** Python, `pandas`, `numpy`, `scipy`, `scikit-learn`, `lightgbm`, `xgboost`, `shap`
- **BI & Visualization:** Microsoft Power BI Desktop, DAX
