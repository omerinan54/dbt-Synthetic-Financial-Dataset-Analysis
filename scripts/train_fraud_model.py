"""Train and compare Pre-Transaction vs Full-Feature Fraud Detection models on PaySim BigQuery marts.

Models benchmarked (on TRANSFER + CASH_OUT subset, temporal split by step_hour):
1. Legacy Rule Baseline (is_flagged_fraud)
2. Pre-Transaction Logistic Regression (balanced)
3. Pre-Transaction LightGBM
4. Pre-Transaction XGBoost
5. Full-Feature LightGBM (post-transaction balance reconciliation comparison)

Outputs PR-AUC, ROC-AUC, F1/F2 at validation-tuned threshold, Amount Recall ($ saved),
and SHAP feature importance.

Requirements:
    pip install google-cloud-bigquery db-dtypes pandas numpy scikit-learn lightgbm xgboost shap matplotlib seaborn
"""

import argparse
import numpy as np
import pandas as pd
from google.cloud import bigquery
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb
import xgboost as xgb


def detect_mart_dataset(client: bigquery.Client) -> str:
    datasets = [d.dataset_id for d in client.list_datasets()]
    candidates = [ds for ds in datasets if ds.endswith("mart_paysim")]
    if not candidates:
        raise ValueError(f"mart_paysim dataseti bulunamadı. Mevcut datasetler: {datasets}")
    return candidates[0]


def load_data_from_bigquery(project_id: str, mart_dataset: str) -> pd.DataFrame:
    client = bigquery.Client(project=project_id)
    query = f"""
    SELECT
        step_hour,
        sim_hour_of_day,
        tx_type,
        CAST(amount AS FLOAT64) AS amount,
        CAST(old_balance_orig AS FLOAT64) AS old_balance_orig,
        CAST(new_balance_orig AS FLOAT64) AS new_balance_orig,
        CAST(old_balance_dest AS FLOAT64) AS old_balance_dest,
        CAST(new_balance_dest AS FLOAT64) AS new_balance_dest,
        CAST(error_balance_orig AS FLOAT64) AS error_balance_orig,
        CAST(error_balance_dest AS FLOAT64) AS error_balance_dest,
        is_orig_balance_drained,
        is_dest_balance_unchanged_zero,
        is_fraud,
        is_flagged_fraud
    FROM `{project_id}.{mart_dataset}.fct_transactions`
    WHERE tx_type IN ('TRANSFER', 'CASH_OUT')
    """
    df = client.query(query).to_dataframe()
    return df


def engineer_features(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str]]:
    df = df.copy()
    df["is_transfer"] = (df["tx_type"] == "TRANSFER").astype(np.int8)
    df["is_night_00_05"] = df["sim_hour_of_day"].between(0, 5).astype(np.int8)
    df["hour_sin"] = np.sin(2 * np.pi * df["sim_hour_of_day"] / 24.0).astype(np.float32)
    df["hour_cos"] = np.cos(2 * np.pi * df["sim_hour_of_day"] / 24.0).astype(np.float32)

    df["log1p_amount"] = np.log1p(df["amount"]).astype(np.float32)
    df["log1p_old_org"] = np.log1p(df["old_balance_orig"]).astype(np.float32)
    df["log1p_old_dst"] = np.log1p(df["old_balance_dest"]).astype(np.float32)

    df["is_orig_zero_before"] = (df["old_balance_orig"] == 0).astype(np.int8)
    df["is_dest_zero_before"] = (df["old_balance_dest"] == 0).astype(np.int8)
    df["orig_covers_amount"] = (df["old_balance_orig"] >= df["amount"]).astype(np.int8)
    df["amount_to_old_org_ratio"] = (df["amount"] / (df["old_balance_orig"] + 1.0)).astype(np.float32)
    df["projected_rem_orig"] = (df["old_balance_orig"] - df["amount"]).astype(np.float32)
    df["is_exact_balance_request"] = (
        (df["amount"] > 0) & (np.abs(df["old_balance_orig"] - df["amount"]) <= 0.02)
    ).astype(np.int8)

    # Downcast post-transaction columns too
    for col in ["amount", "old_balance_orig", "new_balance_orig", "old_balance_dest", "new_balance_dest", "error_balance_orig"]:
        df[col] = df[col].astype(np.float32)
    df["error_balance_dest"] = df["error_balance_dest"].fillna(0.0).astype(np.float32)
    df["is_orig_balance_drained"] = df["is_orig_balance_drained"].astype(np.int8)
    df["is_dest_balance_unchanged_zero"] = df["is_dest_balance_unchanged_zero"].astype(np.int8)
    df["y"] = df["is_fraud"].astype(np.int8)

    pre_features = [
        "is_transfer",
        "amount",
        "log1p_amount",
        "old_balance_orig",
        "log1p_old_org",
        "old_balance_dest",
        "log1p_old_dst",
        "is_orig_zero_before",
        "is_dest_zero_before",
        "orig_covers_amount",
        "amount_to_old_org_ratio",
        "projected_rem_orig",
        "is_exact_balance_request",
        "sim_hour_of_day",
        "hour_sin",
        "hour_cos",
        "is_night_00_05",
    ]

    full_features = pre_features + [
        "new_balance_orig",
        "new_balance_dest",
        "error_balance_orig",
        "error_balance_dest",
        "is_orig_balance_drained",
        "is_dest_balance_unchanged_zero",
    ]
    return df, pre_features, full_features


def best_f2_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    prec, rec, thresh = precision_recall_curve(y_true, y_prob)
    beta = 2.0
    f2 = (1 + beta**2) * (prec[:-1] * rec[:-1]) / np.maximum((beta**2 * prec[:-1]) + rec[:-1], 1e-12)
    best_idx = int(np.argmax(f2))
    return float(thresh[best_idx])


def evaluate_predictions(
    name: str,
    y_true: np.ndarray,
    y_prob: np.ndarray,
    amounts: np.ndarray,
    threshold: float,
) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    total_fraud_amt = float(amounts[y_true == 1].sum())
    caught_fraud_amt = float(amounts[(y_true == 1) & (y_pred == 1)].sum())
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()

    return {
        "Model": name,
        "Threshold": threshold,
        "PR-AUC": average_precision_score(y_true, y_prob),
        "ROC-AUC": roc_auc_score(y_true, y_prob),
        "Precision": precision_score(y_true, y_pred, zero_division=0),
        "Recall": recall_score(y_true, y_pred, zero_division=0),
        "F1": f1_score(y_true, y_pred, zero_division=0),
        "F2": fbeta_score(y_true, y_pred, beta=2.0, zero_division=0),
        "TP": int(tp),
        "FP": int(fp),
        "FN": int(fn),
        "Amount_Recall_Pct": (caught_fraud_amt / total_fraud_amt * 100.0) if total_fraud_amt > 0 else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="PaySim Fraud Prediction benchmark (Pre vs Full features).")
    parser.add_argument("--project-id", default="astute-solstice-419415")
    parser.add_argument("--mart-dataset", default=None)
    args = parser.parse_args()

    client = bigquery.Client(project=args.project_id)
    mart_dataset = args.mart_dataset or detect_mart_dataset(client)
    print(f"Mart dataset: {args.project_id}.{mart_dataset}")

    df_raw = load_data_from_bigquery(args.project_id, mart_dataset)
    print(f"TRANSFER + CASH_OUT satır sayısı: {len(df_raw):,} | Fraud: {int(df_raw['is_fraud'].sum()):,}")

    df, pre_cols, full_cols = engineer_features(df_raw)

    # Zamansal bölme (Gün 31 step > 720 yalnızca fraud içerdiği için Test 601-720 arası tutulur)
    train_df = df[df["step_hour"] <= 480]
    val_df = df[(df["step_hour"] > 480) & (df["step_hour"] <= 600)]
    test_df = df[(df["step_hour"] > 600) & (df["step_hour"] <= 720)]

    print(
        f"Train: {len(train_df):,} ({int(train_df['y'].sum()):,} fraud) | "
        f"Val: {len(val_df):,} ({int(val_df['y'].sum()):,} fraud) | "
        f"Test: {len(test_df):,} ({int(test_df['y'].sum()):,} fraud)"
    )

    y_train, y_val, y_test = train_df["y"].to_numpy(), val_df["y"].to_numpy(), test_df["y"].to_numpy()
    amt_test = test_df["amount"].to_numpy()
    spw = float((y_train == 0).sum() / max((y_train == 1).sum(), 1))

    results = []

    # 0) Eski kural motoru baseline
    rule_prob_test = test_df["is_flagged_fraud"].astype(float).to_numpy()
    results.append(evaluate_predictions("0. Eski Kural (is_flagged_fraud)", y_test, rule_prob_test, amt_test, 0.5))

    # 1) Pre-Transaction Logistic Regression
    lr = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=500, random_state=42)),
    ])
    lr.fit(train_df[pre_cols], y_train)
    lr_val_p = lr.predict_proba(val_df[pre_cols])[:, 1]
    lr_th = best_f2_threshold(y_val, lr_val_p)
    results.append(evaluate_predictions("1. Pre-Tx LogisticRegression", y_test, lr.predict_proba(test_df[pre_cols])[:, 1], amt_test, lr_th))

    # 2) Pre-Transaction LightGBM
    lgbm_pre = lgb.LGBMClassifier(
        n_estimators=1000,
        learning_rate=0.05,
        num_leaves=63,
        scale_pos_weight=spw,
        random_state=42,
        n_jobs=-1,
        verbose=-1,
    )
    lgbm_pre.fit(
        train_df[pre_cols], y_train,
        eval_set=[(val_df[pre_cols], y_val)],
        eval_metric="average_precision",
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    lgbm_pre_th = best_f2_threshold(y_val, lgbm_pre.predict_proba(val_df[pre_cols])[:, 1])
    results.append(evaluate_predictions("2. Pre-Tx LightGBM", y_test, lgbm_pre.predict_proba(test_df[pre_cols])[:, 1], amt_test, lgbm_pre_th))

    # 3) Pre-Transaction XGBoost
    xgb_pre = xgb.XGBClassifier(
        n_estimators=1000,
        learning_rate=0.05,
        max_depth=6,
        scale_pos_weight=spw,
        eval_metric="aucpr",
        early_stopping_rounds=50,
        tree_method="hist",
        random_state=42,
        n_jobs=-1,
    )
    xgb_pre.fit(train_df[pre_cols], y_train, eval_set=[(val_df[pre_cols], y_val)], verbose=False)
    xgb_pre_th = best_f2_threshold(y_val, xgb_pre.predict_proba(val_df[pre_cols])[:, 1])
    results.append(evaluate_predictions("3. Pre-Tx XGBoost", y_test, xgb_pre.predict_proba(test_df[pre_cols])[:, 1], amt_test, xgb_pre_th))

    # 4) Full-Feature LightGBM (Post-Transaction bakiye mutabakatı dahil kıyaslama)
    lgbm_full = lgb.LGBMClassifier(
        n_estimators=1000,
        learning_rate=0.05,
        num_leaves=63,
        scale_pos_weight=spw,
        random_state=42,
        n_jobs=-1,
        verbose=-1,
    )
    lgbm_full.fit(
        train_df[full_cols], y_train,
        eval_set=[(val_df[full_cols], y_val)],
        eval_metric="average_precision",
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    lgbm_full_th = best_f2_threshold(y_val, lgbm_full.predict_proba(val_df[full_cols])[:, 1])
    results.append(evaluate_predictions("4. Full-Feature LightGBM", y_test, lgbm_full.predict_proba(test_df[full_cols])[:, 1], amt_test, lgbm_full_th))

    res_df = pd.DataFrame(results)
    print("\n" + "=" * 90)
    print("TEST SETİ MODEL KARŞILAŞTIRMASI (step_hour 601-720)")
    print("=" * 90)
    print(res_df.to_string(index=False))


if __name__ == "__main__":
    main()
