"""Compute comprehensive descriptive statistics from PaySim dbt mart tables in BigQuery.

Runs aggregations directly in BigQuery (fast, minimal memory footprint) and prints
formatted summary tables for reporting, thesis/academic documentation, and BI validation.

Requirements:
    pip install google-cloud-bigquery pandas db-dtypes
"""

import argparse
import pandas as pd
from google.cloud import bigquery


def detect_mart_dataset(client: bigquery.Client) -> str:
    datasets = [d.dataset_id for d in client.list_datasets()]
    candidates = [ds for ds in datasets if ds.endswith("mart_paysim")]
    if not candidates:
        raise ValueError(f"mart_paysim dataseti bulunamadı. Mevcut datasetler: {datasets}")
    return candidates[0]


def print_section(title: str) -> None:
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def run_descriptive_stats(project_id: str, mart_dataset: str) -> None:
    client = bigquery.Client(project=project_id)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 140)
    pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

    # 1. Genel Veri Seti Özeti
    print_section("1. GENEL VERİ SETİ ÖZETİ (fct_transactions)")
    q_overview = f"""
    SELECT
        COUNT(*) AS toplam_islem,
        COUNT(DISTINCT orig_account_id) AS tekil_gonderen,
        COUNT(DISTINCT dest_account_id) AS tekil_alici,
        MIN(step_hour) AS min_saat,
        MAX(step_hour) AS max_saat,
        COUNT(DISTINCT sim_day) AS toplam_gun,
        SUM(CAST(amount AS FLOAT64)) AS toplam_hacim,
        COUNTIF(is_fraud) AS fraud_sayisi,
        COUNTIF(NOT is_fraud) AS normal_sayisi,
        SAFE_DIVIDE(COUNTIF(is_fraud), COUNT(*)) * 100 AS fraud_orani_pct,
        SAFE_DIVIDE(COUNTIF(NOT is_fraud), NULLIF(COUNTIF(is_fraud), 0)) AS dengesizlik_orani_1_e_N,
        COUNTIF(is_flagged_fraud) AS kural_bayragi_sayisi,
        SUM(CASE WHEN is_fraud THEN CAST(amount AS FLOAT64) ELSE 0 END) AS toplam_fraud_tutari,
        SUM(CASE WHEN is_flagged_fraud THEN CAST(amount AS FLOAT64) ELSE 0 END) AS kural_yakalanan_tutar
    FROM `{project_id}.{mart_dataset}.fct_transactions`
    """
    df_overview = client.query(q_overview).to_dataframe()
    print(df_overview.T.rename(columns={0: "Deger"}))

    # 2. Sayısal Değişkenler İçin Betimsel İstatistikler (Tüm Veri)
    print_section("2. SAYISAL DEĞİŞKENLERİN BETİMSEL İSTATİSTİKLERİ (TÜM VERİ)")
    numeric_cols = [
        "amount",
        "old_balance_orig",
        "new_balance_orig",
        "old_balance_dest",
        "new_balance_dest",
        "error_balance_orig",
        "error_balance_dest",
    ]
    union_parts = []
    for col in numeric_cols:
        union_parts.append(
            f"""
            SELECT
                '{col}' AS degisken,
                COUNT({col}) AS n_dolu,
                COUNT(*) - COUNT({col}) AS n_eksik,
                AVG(CAST({col} AS FLOAT64)) AS ortalama,
                STDDEV_SAMP(CAST({col} AS FLOAT64)) AS std_sapma,
                MIN(CAST({col} AS FLOAT64)) AS minimum,
                APPROX_QUANTILES(CAST({col} AS FLOAT64), 100)[OFFSET(25)] AS q1_p25,
                APPROX_QUANTILES(CAST({col} AS FLOAT64), 100)[OFFSET(50)] AS medyan_p50,
                APPROX_QUANTILES(CAST({col} AS FLOAT64), 100)[OFFSET(75)] AS q3_p75,
                APPROX_QUANTILES(CAST({col} AS FLOAT64), 100)[OFFSET(95)] AS p95,
                APPROX_QUANTILES(CAST({col} AS FLOAT64), 100)[OFFSET(99)] AS p99,
                MAX(CAST({col} AS FLOAT64)) AS maksimum,
                COUNTIF({col} = 0) AS sifir_sayisi,
                SAFE_DIVIDE(COUNTIF({col} = 0), COUNT({col})) * 100 AS sifir_orani_pct
            FROM `{project_id}.{mart_dataset}.fct_transactions`
            """
        )
    df_num = client.query("\nUNION ALL\n".join(union_parts)).to_dataframe()
    df_num["iqr"] = df_num["q3_p75"] - df_num["q1_p25"]
    print(df_num.to_string(index=False))

    # 3. Fraud vs Normal Karşılaştırmalı Tutar & Bakiye İstatistikleri
    print_section("3. FRAUD vs NORMAL İŞLEMLER KARŞILAŞTIRMALI İSTATİSTİKLERİ (amount & old_balance_orig)")
    q_comp = f"""
    SELECT
        is_fraud,
        COUNT(*) AS n,
        AVG(CAST(amount AS FLOAT64)) AS tutar_ortalama,
        STDDEV_SAMP(CAST(amount AS FLOAT64)) AS tutar_std,
        MIN(CAST(amount AS FLOAT64)) AS tutar_min,
        APPROX_QUANTILES(CAST(amount AS FLOAT64), 100)[OFFSET(25)] AS tutar_q1,
        APPROX_QUANTILES(CAST(amount AS FLOAT64), 100)[OFFSET(50)] AS tutar_medyan,
        APPROX_QUANTILES(CAST(amount AS FLOAT64), 100)[OFFSET(75)] AS tutar_q3,
        MAX(CAST(amount AS FLOAT64)) AS tutar_max,
        AVG(CAST(old_balance_orig AS FLOAT64)) AS eski_bakiye_ort,
        APPROX_QUANTILES(CAST(old_balance_orig AS FLOAT64), 100)[OFFSET(50)] AS eski_bakiye_medyan
    FROM `{project_id}.{mart_dataset}.fct_transactions`
    GROUP BY is_fraud
    ORDER BY is_fraud DESC
    """
    print(client.query(q_comp).to_dataframe().to_string(index=False))

    # 4. İşlem Türü (tx_type) Dağılımı
    print_section("4. İŞLEM TÜRÜ (tx_type) FREKANS VE RİSK DAĞILIMI")
    q_type = f"""
    SELECT
        tx_type,
        COUNT(*) AS islem_sayisi,
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER() AS islem_payi_pct,
        SUM(CAST(amount AS FLOAT64)) AS toplam_hacim,
        AVG(CAST(amount AS FLOAT64)) AS ortalama_tutar,
        APPROX_QUANTILES(CAST(amount AS FLOAT64), 100)[OFFSET(50)] AS medyan_tutar,
        COUNTIF(is_fraud) AS fraud_sayisi,
        SAFE_DIVIDE(COUNTIF(is_fraud), COUNT(*)) * 100 AS tur_ici_fraud_pct,
        COUNTIF(is_flagged_fraud) AS flagged_sayisi
    FROM `{project_id}.{mart_dataset}.fct_transactions`
    GROUP BY tx_type
    ORDER BY islem_sayisi DESC
    """
    print(client.query(q_type).to_dataframe().to_string(index=False))

    # 5. Tutar Bantları (amount_bucket) Dağılımı
    print_section("5. TUTAR BANTLARI (amount_bucket) DAĞILIMI")
    q_amt_bucket = f"""
    SELECT
        amount_bucket,
        SUM(tx_count) AS islem_sayisi,
        SUM(CASE WHEN is_fraud THEN tx_count ELSE 0 END) AS fraud_sayisi,
        SAFE_DIVIDE(SUM(CASE WHEN is_fraud THEN tx_count ELSE 0 END), SUM(tx_count)) * 100 AS fraud_orani_pct,
        SUM(CAST(total_amount AS FLOAT64)) AS toplam_hacim
    FROM `{project_id}.{mart_dataset}.mart_amount_distribution`
    GROUP BY amount_bucket, amount_bucket_sort_order
    ORDER BY amount_bucket_sort_order
    """
    print(client.query(q_amt_bucket).to_dataframe().to_string(index=False))

    # 6. Zaman Dilimi (time_of_day_bucket) Özeti
    print_section("6. ZAMAN DİLİMİ (time_of_day_bucket) ÖZETİ")
    q_time = f"""
    SELECT
        time_of_day_bucket,
        SUM(tx_count) AS islem_sayisi,
        SUM(fraud_count) AS fraud_sayisi,
        SAFE_DIVIDE(SUM(fraud_count), SUM(tx_count)) * 100 AS fraud_orani_pct,
        SUM(CAST(total_amount AS FLOAT64)) AS toplam_hacim,
        SUM(CAST(fraud_amount AS FLOAT64)) AS fraud_hacmi
    FROM `{project_id}.{mart_dataset}.mart_fraud_hourly_summary`
    GROUP BY time_of_day_bucket, time_of_day_sort_order
    ORDER BY time_of_day_sort_order
    """
    print(client.query(q_time).to_dataframe().to_string(index=False))

    # 7. Risk Sinyalleri ve Alıcı Tipi Özeti
    print_section("7. RİSK SİNYALLERİ VE HESAP ÖZETİ (mart_risk_signals_summary)")
    q_risk = f"""
    SELECT
        is_fraud,
        SUM(tx_count) AS islem_sayisi,
        SUM(CASE WHEN is_orig_balance_drained THEN tx_count ELSE 0 END) AS hesap_sifirlanan_islem,
        SAFE_DIVIDE(SUM(CASE WHEN is_orig_balance_drained THEN tx_count ELSE 0 END), SUM(tx_count)) * 100 AS hesap_sifirlama_pct,
        SUM(CASE WHEN is_dest_balance_unchanged_zero THEN tx_count ELSE 0 END) AS alici_sifir_kalan,
        SUM(CASE WHEN has_same_step_amount_pair THEN tx_count ELSE 0 END) AS eslesen_transfer_cashout,
        SUM(CASE WHEN is_zero_amount_tx THEN tx_count ELSE 0 END) AS sifir_tutarli_islem
    FROM `{project_id}.{mart_dataset}.mart_risk_signals_summary`
    GROUP BY is_fraud
    ORDER BY is_fraud DESC
    """
    print(client.query(q_risk).to_dataframe().to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="PaySim dbt BigQuery mart tabloları için betimsel istatistikler.")
    parser.add_argument("--project-id", default="astute-solstice-419415")
    parser.add_argument("--mart-dataset", default=None, help="Belirtilmezse *mart_paysim otomatik bulunur")
    args = parser.parse_args()

    client = bigquery.Client(project=args.project_id)
    mart_dataset = args.mart_dataset or detect_mart_dataset(client)
    print(f"Kullanılan Mart Dataset: {args.project_id}.{mart_dataset}")
    run_descriptive_stats(args.project_id, mart_dataset)


if __name__ == "__main__":
    main()
