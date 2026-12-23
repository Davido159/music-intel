"""Treinamento temporal Walk-Forward com LightGBM + SHAP e features históricas."""

import json
from pathlib import Path
import pickle
import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import TimeSeriesSplit

from src.db.store import ROOT_DIR, upsert_dataframe
from src.ml.features_and_levels import build_feature_matrix

MODEL_PATH = ROOT_DIR / "data" / "processed" / "lgbm_momentum.pkl"

FEATURE_COLS = [
    "best_rank",
    "avg_rank",
    "rank_lag_1",
    "rank_rolling_3w",
    "max_zscore",
    "avg_rank_delta",
    "sources_count",
    "tracks_count",
    "num_countries",
    "hist_total_days",
    "hist_top10_days",
    "hist_best_peak",
    "hist_streams_log",
    "gdp_pcap_ppp",
    "internet_users_pct",
    "fx_30d_pct",
    "market_news_count",
    "market_news_tone",
]


def prepare_supervised_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Cria target temporal: artista melhora >= 3 posições ou entra no Top 20 na próxima janela."""
    df = df.sort_values(["canonical_artist", "snapshot_date"]).copy()
    df["next_best_rank"] = df.groupby("canonical_artist")["best_rank"].shift(-1)
    supervised = df[df["next_best_rank"].notna()].copy()
    supervised["target_rising"] = (
        ((supervised["best_rank"] - supervised["next_best_rank"]) >= 3)
        | (supervised["next_best_rank"] <= 20)
    ).astype(int)
    return supervised.sort_values("snapshot_date").reset_index(drop=True)


def _make_model() -> lgb.LGBMClassifier:
    return lgb.LGBMClassifier(
        n_estimators=160,
        learning_rate=0.04,
        num_leaves=15,
        min_child_samples=8,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
    )


def train_and_explain() -> dict:
    """Executa validação Walk-Forward (TimeSeriesSplit), treina modelo final e grava SHAP."""
    features_df = build_feature_matrix()
    if features_df.empty:
        raise RuntimeError("Base de features vazia. Execute a ingestão primeiro.")

    sup = prepare_supervised_dataset(features_df)
    dates = sorted(sup["snapshot_date"].unique())
    if len(dates) < 3:
        raise RuntimeError("São necessárias pelo menos 3 datas históricas para Walk-Forward.")

    # Walk-Forward Cross-Validation por data (sem vazamento temporal)
    n_splits = min(4, len(dates) - 1)
    tscv = TimeSeriesSplit(n_splits=n_splits)
    fold_aucs: list[float] = []

    for train_date_idx, valid_date_idx in tscv.split(dates):
        train_dates = set(dates[i] for i in train_date_idx)
        valid_dates = set(dates[i] for i in valid_date_idx)
        tr = sup[sup["snapshot_date"].isin(train_dates)]
        va = sup[sup["snapshot_date"].isin(valid_dates)]
        if tr.empty or va.empty or va["target_rising"].nunique() < 2:
            continue
        cv_model = _make_model()
        cv_model.fit(tr[FEATURE_COLS], tr["target_rising"])
        probs = cv_model.predict_proba(va[FEATURE_COLS])[:, 1]
        fold_aucs.append(float(roc_auc_score(va["target_rising"], probs)))

    # Treino final em todo o histórico supervisionado até a janela mais recente
    model = _make_model()
    model.fit(sup[FEATURE_COLS], sup["target_rising"])

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)

    # Inferência + SHAP no snapshot mais recente
    latest_date = features_df["snapshot_date"].max()
    latest = features_df[features_df["snapshot_date"] == latest_date].copy()
    X_latest = latest[FEATURE_COLS]
    probs_latest = model.predict_proba(X_latest)[:, 1]

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_latest)
    if isinstance(shap_values, list):
        shap_matrix = shap_values[1]
    elif shap_values.ndim == 3:
        shap_matrix = shap_values[:, :, 1]
    else:
        shap_matrix = shap_values

    explanations = []
    for idx in range(len(latest)):
        row_shap = shap_matrix[idx]
        top_idx = np.argsort(np.abs(row_shap))[::-1][:3]
        drivers = [
            {
                "feature": FEATURE_COLS[j],
                "impact": round(float(row_shap[j]), 4),
                "value": round(float(X_latest.iloc[idx, j]), 3),
            }
            for j in top_idx
        ]
        explanations.append(
            json.dumps(
                {
                    "rise_probability": round(float(probs_latest[idx]), 4),
                    "top_drivers": drivers,
                },
                ensure_ascii=False,
            )
        )

    latest["explanation_json"] = explanations
    out = latest[
        [
            "snapshot_date",
            "canonical_artist",
            "tier_level",
            "tier_label",
            "momentum_score",
            "countries_active",
            "explanation_json",
            "primary_genre",
            "momentum_status",
            "decay_reason",
        ]
    ].rename(columns={"canonical_artist": "artist_name"})
    upserted = upsert_dataframe("artist_levels", out)

    return {
        "supervised_rows": len(sup),
        "historical_dates": len(dates),
        "walk_forward_folds": len(fold_aucs),
        "walk_forward_roc_auc_mean": round(float(np.mean(fold_aucs)), 4) if fold_aucs else None,
        "walk_forward_roc_auc_std": round(float(np.std(fold_aucs)), 4) if fold_aucs else None,
        "artists_scored": upserted,
        "model_path": str(MODEL_PATH),
    }


if __name__ == "__main__":
    metrics = train_and_explain()
    print("Treino Walk-Forward concluído:", metrics)
