"""Run statistical hypothesis tests on PaySim dbt mart tables in BigQuery.

Hypotheses tested:
1. H1: Transaction type vs fraud (Chi-Square Test of Independence + Cramer's V)
2. H2: Transaction amount vs fraud (Mann-Whitney U + Welch's t-test on raw/log1p + TRANSFER/CASH_OUT subset)
3. H3: Transaction time of day vs fraud (Chi-Square Test of Independence + hourly fraud rates)

Requirements:
    pip install google-cloud-bigquery pandas numpy scipy db-dtypes
"""

import argparse
import math
import numpy as np
import pandas as pd
from google.cloud import bigquery
from scipy import stats


def cramers_v(chi2: float, n: int, r: int, c: int) -> float:
    denom = n * min(r - 1, c - 1)
    return math.sqrt(chi2 / denom) if denom > 0 else 0.0


def run_h1_tx_type_vs_fraud(client: bigquery.Client, project_id: str, mart_dataset: str) -> None:
    print("\n" + "=" * 70)
    print("HİPOTEZ 1: İşlem Türü (tx_type) ve Dolandırıcılık (is_fraud) İlişkisi")
    print("=" * 70)

    query = f"""
    SELECT
        tx_type,
        SUM(CASE WHEN is_fraud THEN tx_count ELSE 0 END) AS fraud_cnt,
        SUM(CASE WHEN NOT is_fraud THEN tx_count ELSE 0 END) AS normal_cnt
    FROM `{project_id}.{mart_dataset}.mart_rule_vs_actual_summary`
    GROUP BY tx_type
    ORDER BY tx_type
    """
    df = client.query(query).to_dataframe()
    df["total"] = df["fraud_cnt"] + df["normal_cnt"]
    df["fraud_rate_pct"] = (df["fraud_cnt"] / df["total"]) * 100
    print(df.to_string(index=False))

    contingency = df[["fraud_cnt", "normal_cnt"]].to_numpy()
    chi2, p_val, dof, _ = stats.chi2_contingency(contingency)
    v = cramers_v(chi2, int(contingency.sum()), *contingency.shape)
    print(f"\nChi-Square = {chi2:,.4f}, dof = {dof}, p-value = {p_val:.4e}, Cramer's V = {v:.4f}")
    print("Karar (alpha=0.05):", "H0 REDDEDİLİR (Anlamlı ilişki var)" if p_val < 0.05 else "H0 reddedilemez")


def run_h2_amount_vs_fraud(client: bigquery.Client, project_id: str, mart_dataset: str) -> None:
    print("\n" + "=" * 70)
    print("HİPOTEZ 2: İşlem Tutarı (amount) ve Dolandırıcılık (is_fraud) İlişkisi")
    print("=" * 70)

    query = f"""
    SELECT
        tx_type,
        CAST(amount AS FLOAT64) AS amount,
        is_fraud
    FROM `{project_id}.{mart_dataset}.fct_transactions`
    """
    df = client.query(query).to_dataframe()

    fraud_amt = df.loc[df["is_fraud"], "amount"].to_numpy()
    normal_amt = df.loc[~df["is_fraud"], "amount"].to_numpy()

    for label, arr in [("Fraud (is_fraud=True)", fraud_amt), ("Normal (is_fraud=False)", normal_amt)]:
        q25, q50, q75 = np.percentile(arr, [25, 50, 75])
        skew = stats.skew(arr)
        print(
            f"{label}: n={len(arr):,}, mean={arr.mean():,.2f}, std={arr.std(ddof=1):,.2f}, "
            f"median={q50:,.2f}, IQR={q75 - q25:,.2f}, skewness={skew:.2f}"
        )

    u_stat, u_p = stats.mannwhitneyu(fraud_amt, normal_amt, alternative="two-sided")
    t_raw, t_raw_p = stats.ttest_ind(fraud_amt, normal_amt, equal_var=False)
    t_log, t_log_p = stats.ttest_ind(np.log1p(fraud_amt), np.log1p(normal_amt), equal_var=False)

    print(f"\n[Tüm İşlemler] Mann-Whitney U = {u_stat:,.1f}, p-value = {u_p:.4e}")
    print(f"[Tüm İşlemler] Welch t-test (ham tutar) = {t_raw:.4f}, p-value = {t_raw_p:.4e}")
    print(f"[Tüm İşlemler] Welch t-test (log1p tutar) = {t_log:.4f}, p-value = {t_log_p:.4e}")

    # Alt küme kontrolü: yalnızca riskli iki tür (TRANSFER + CASH_OUT)
    sub = df[df["tx_type"].isin(["TRANSFER", "CASH_OUT"])]
    sub_f = sub.loc[sub["is_fraud"], "amount"].to_numpy()
    sub_n = sub.loc[~sub["is_fraud"], "amount"].to_numpy()
    u_sub, p_sub = stats.mannwhitneyu(sub_f, sub_n, alternative="two-sided")
    print(
        f"[Sadece TRANSFER+CASH_OUT] Fraud medyan={np.median(sub_f):,.2f} vs "
        f"Normal medyan={np.median(sub_n):,.2f} | Mann-Whitney U={u_sub:,.1f}, p={p_sub:.4e}"
    )
    print("Karar (alpha=0.05):", "H0 REDDEDİLİR (Tutar dağılımları anlamlı şekilde farklı)" if u_p < 0.05 else "H0 reddedilemez")


def run_h3_time_vs_fraud(client: bigquery.Client, project_id: str, mart_dataset: str) -> None:
    print("\n" + "=" * 70)
    print("HİPOTEZ 3: İşlem Zamanı ve Dolandırıcılık (is_fraud) İlişkisi")
    print("=" * 70)

    hourly_query = f"""
    SELECT
        sim_hour_of_day,
        SUM(tx_count) AS total_tx,
        SUM(fraud_count) AS fraud_cnt,
        SUM(tx_count) - SUM(fraud_count) AS normal_cnt
    FROM `{project_id}.{mart_dataset}.mart_fraud_hourly_summary`
    GROUP BY sim_hour_of_day
    ORDER BY sim_hour_of_day
    """
    hdf = client.query(hourly_query).to_dataframe()
    hdf["fraud_rate_pct"] = (hdf["fraud_cnt"] / hdf["total_tx"]) * 100
    print("Saatlik (0-23) Özet:")
    print(hdf.to_string(index=False))

    h_cont = hdf[["fraud_cnt", "normal_cnt"]].to_numpy()
    h_chi2, h_p, h_dof, _ = stats.chi2_contingency(h_cont)
    h_v = cramers_v(h_chi2, int(h_cont.sum()), *h_cont.shape)
    print(f"\n[24 Saat] Chi-Square = {h_chi2:,.4f}, dof = {h_dof}, p-value = {h_p:.4e}, Cramer's V = {h_v:.4f}")

    bucket_query = f"""
    SELECT
        time_of_day_bucket,
        time_of_day_sort_order,
        SUM(tx_count) AS total_tx,
        SUM(fraud_count) AS fraud_cnt,
        SUM(tx_count) - SUM(fraud_count) AS normal_cnt
    FROM `{project_id}.{mart_dataset}.mart_fraud_hourly_summary`
    GROUP BY time_of_day_bucket, time_of_day_sort_order
    ORDER BY time_of_day_sort_order
    """
    bdf = client.query(bucket_query).to_dataframe()
    bdf["fraud_rate_pct"] = (bdf["fraud_cnt"] / bdf["total_tx"]) * 100
    print("\nZaman Dilimi Özeti:")
    print(bdf.drop(columns=["time_of_day_sort_order"]).to_string(index=False))

    b_cont = bdf[["fraud_cnt", "normal_cnt"]].to_numpy()
    b_chi2, b_p, b_dof, _ = stats.chi2_contingency(b_cont)
    b_v = cramers_v(b_chi2, int(b_cont.sum()), *b_cont.shape)
    print(f"\n[Zaman Dilimleri] Chi-Square = {b_chi2:,.4f}, dof = {b_dof}, p-value = {b_p:.4e}, Cramer's V = {b_v:.4f}")
    print("Karar (alpha=0.05):", "H0 REDDEDİLİR (Zaman dilimi ile fraud arasında anlamlı ilişki var)" if h_p < 0.05 else "H0 reddedilemez")


def main() -> None:
    parser = argparse.ArgumentParser(description="BigQuery dbt mart tabloları üzerinde 3 hipotez testini çalıştırır.")
    parser.add_argument("--project-id", default="astute-solstice-419415")
    parser.add_argument("--mart-dataset", default="dbt_paysim_dev_mart_paysim")
    args = parser.parse_args()

    client = bigquery.Client(project=args.project_id)
    run_h1_tx_type_vs_fraud(client, args.project_id, args.mart_dataset)
    run_h2_amount_vs_fraud(client, args.project_id, args.mart_dataset)
    run_h3_time_vs_fraud(client, args.project_id, args.mart_dataset)


if __name__ == "__main__":
    main()
