"""Engenharia de features cross-market, Estágio de Carreira (Níveis 1-4) e Diagnóstico de Queda."""

import json
import numpy as np
import pandas as pd

from src.db.store import get_connection, upsert_dataframe
from src.etl.normalize import clean_artist_name

TIER_LABELS = {
    1: "Radar Emergente",
    2: "Tração Nacional",
    3: "Expansão Regional",
    4: "Mainstream / Superstar",
}

# Fallback para atos globais caso ainda não estejam no histórico acumulado
GLOBAL_SUPERSTARS = frozenset(
    {
        "bts",
        "blackpink",
        "twice",
        "stray kids",
        "seventeen",
        "newjeans",
        "taylor swift",
        "the weeknd",
        "ariana grande",
        "bruno mars",
        "yoasobi",
        "kenshi yonezu",
        "ado",
        "mrs. green apple",
        "bigbang",
    }
)


def classify_tier(
    artist_name: str,
    num_countries: int,
    best_rank: int,
    sources_count: int,
    hist_countries: int,
    hist_total_days: int,
    hist_top10_days: int,
    hist_best_peak: int,
    tracks_count: int,
) -> int:
    """Classifica o Estágio de Carreira (1 a 4) usando histórico multi-ano + presença atual."""
    if artist_name.strip().lower() in GLOBAL_SUPERSTARS:
        return 4
    if hist_countries >= 3 or num_countries >= 3:
        return 4
    if hist_top10_days >= 30 or (hist_countries >= 2 and hist_total_days >= 120):
        return 4
    if (hist_countries >= 2 or num_countries >= 2) and (
        best_rank <= 15 or hist_best_peak <= 10 or tracks_count >= 3
    ):
        return 4
    if num_countries == 2 or hist_countries == 2:
        return 3
    if best_rank <= 30 or sources_count >= 2 or hist_total_days >= 45:
        return 2
    return 1


def diagnose_momentum_and_decay(
    avg_rank_delta: float,
    best_rank: int,
    num_countries: int,
    hist_countries: int,
    hist_total_days: int,
    market_news_tone: float,
    fx_30d_pct: float,
) -> tuple[str, str | None]:
    """Determina status de momentum e o motivo técnico da queda (baseado em Chart Survival / Shin & Park)."""
    if avg_rank_delta >= 2.0:
        return "Em Ascensão", None
    if avg_rank_delta > -2.5 and best_rank <= 25:
        return "Estável", None

    if avg_rank_delta <= -2.5:
        if best_rank <= 20 and hist_total_days <= 30:
            return (
                "Em Queda",
                "Correção pós-pico de lançamento (efeito fandom/estreia sem retenção casual contínua)",
            )
        if hist_countries > num_countries:
            return (
                "Em Queda",
                "Retração regional (perdeu presença em mercado secundário mantendo apenas base local)",
            )
        if hist_total_days >= 90:
            return (
                "Em Queda",
                "Desgaste de ciclo / saturação (perda gradual após longa permanência histórica)",
            )
        if market_news_tone < -0.5 or fx_30d_pct > 2.0:
            return (
                "Em Queda",
                "Pressão externa (tom de mídia desfavorável ou desaceleração de consumo local)",
            )
        return (
            "Em Queda",
            "Perda de velocidade relativa frente a novos lançamentos da semana",
        )

    return "Estável", None


def build_feature_matrix() -> pd.DataFrame:
    """Cruza charts normalizados + histórico multi-ano + lags + economia + notícias."""
    con = get_connection()
    charts = con.execute("SELECT * FROM chart_entries").fetchdf()
    econ = con.execute("SELECT * FROM economy_indicators").fetchdf()
    news = con.execute("SELECT * FROM news_signals").fetchdf()
    hist_totals = con.execute("SELECT * FROM artist_historical_totals").fetchdf()
    con.close()

    if charts.empty:
        return pd.DataFrame()

    charts["canonical_artist"] = charts["artist_name"].map(clean_artist_name)

    charts["rank_zscore"] = charts.groupby(["snapshot_date", "country_code", "source"])[
        "rank"
    ].transform(lambda s: -(s - s.mean()) / (s.std(ddof=0) or 1.0))

    charts["rank_delta"] = np.where(
        charts["prev_rank"].notna(),
        charts["prev_rank"] - charts["rank"],
        0.0,
    )

    # Histórico local de snapshots + histórico multi-ano do Kworb
    local_hist = (
        charts.groupby("canonical_artist", as_index=False)
        .agg(
            local_countries=("country_code", "nunique"),
            local_appearances=("snapshot_date", "nunique"),
            main_genre=(
                "primary_genre",
                lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else "Asian Pop",
            ),
        )
        .set_index("canonical_artist")
    )

    if not hist_totals.empty:
        hist_totals["key"] = hist_totals["artist_name"].str.lower()
        kworb_hist = (
            hist_totals.groupby("key", as_index=False)
            .agg(
                kw_countries=("country_code", "nunique"),
                kw_days=("total_days", "sum"),
                kw_top10=("top10_days", "sum"),
                kw_peak=("best_peak", "min"),
                kw_streams=("total_streams", "sum"),
            )
            .set_index("key")
        )
    else:
        kworb_hist = pd.DataFrame()

    econ_latest = (
        econ.sort_values("period")
        .groupby(["country_code", "indicator_code"], as_index=False)
        .last()
        .pivot(index="country_code", columns="indicator_code", values="value")
    )

    news_latest = (
        news.sort_values("snapshot_date")
        .groupby("country_code", as_index=False)
        .last()
        .set_index("country_code")
    )

    grouped = (
        charts.groupby(["snapshot_date", "canonical_artist"], as_index=False)
        .agg(
            best_rank=("rank", "min"),
            avg_rank=("rank", "mean"),
            max_zscore=("rank_zscore", "max"),
            avg_rank_delta=("rank_delta", "mean"),
            sources_count=("source", "nunique"),
            tracks_count=("track_title", "nunique"),
            num_countries=("country_code", "nunique"),
            countries_active=("country_code", lambda s: ",".join(sorted(set(s)))),
        )
    )

    # Lag features temporais por artista (evita erro histórico de olhar só o dia atual)
    grouped = grouped.sort_values(["canonical_artist", "snapshot_date"]).reset_index(drop=True)
    grouped["rank_lag_1"] = (
        grouped.groupby("canonical_artist")["best_rank"].shift(1).fillna(grouped["best_rank"])
    )
    grouped["rank_rolling_3w"] = (
        grouped.groupby("canonical_artist")["best_rank"]
        .transform(lambda s: s.rolling(3, min_periods=1).mean())
    )

    gdp_vals, net_vals, fx_vals, news_counts, news_tones = [], [], [], [], []
    for countries_str in grouped["countries_active"]:
        c_list = countries_str.split(",")
        gdp_vals.append(
            float(
                np.nanmean(
                    [econ_latest.get("NY.GDP.PCAP.PP.CD", {}).get(c, np.nan) for c in c_list]
                )
            )
            if "NY.GDP.PCAP.PP.CD" in econ_latest
            else 0.0
        )
        net_vals.append(
            float(
                np.nanmean(
                    [econ_latest.get("IT.NET.USER.ZS", {}).get(c, np.nan) for c in c_list]
                )
            )
            if "IT.NET.USER.ZS" in econ_latest
            else 0.0
        )
        fx_col = [col for col in econ_latest.columns if col.endswith("_30D_PCT")]
        fx_c = [
            econ_latest.loc[c, fx_col].dropna().mean()
            for c in c_list
            if fx_col and c in econ_latest.index
        ]
        fx_vals.append(float(np.nanmean(fx_c)) if fx_c else 0.0)

        n_cnt = [news_latest.loc[c, "article_count"] for c in c_list if c in news_latest.index]
        n_ton = [news_latest.loc[c, "avg_tone"] for c in c_list if c in news_latest.index]
        news_counts.append(float(np.mean(n_cnt)) if n_cnt else 0.0)
        news_tones.append(float(np.mean(n_ton)) if n_ton else 0.0)

    grouped["gdp_pcap_ppp"] = np.nan_to_num(gdp_vals, nan=0.0)
    grouped["internet_users_pct"] = np.nan_to_num(net_vals, nan=0.0)
    grouped["fx_30d_pct"] = np.nan_to_num(fx_vals, nan=0.0)
    grouped["market_news_count"] = news_counts
    grouped["market_news_tone"] = news_tones

    tiers, statuses, reasons, genres = [], [], [], []
    h_days_list, h_top10_list, h_peak_list, h_streams_log = [], [], [], []

    for _, row in grouped.iterrows():
        art = str(row["canonical_artist"])
        art_key = art.lower()

        l_row = local_hist.loc[art] if art in local_hist.index else None
        l_countries = int(l_row["local_countries"]) if l_row is not None else int(row["num_countries"])
        l_apps = int(l_row["local_appearances"]) if l_row is not None else 1
        genre = str(l_row["main_genre"]) if l_row is not None else "Asian Pop"

        if not kworb_hist.empty and art_key in kworb_hist.index:
            k_row = kworb_hist.loc[art_key]
            h_countries = max(l_countries, int(k_row["kw_countries"]))
            h_days = max(l_apps, int(k_row["kw_days"]))
            h_top10 = int(k_row["kw_top10"])
            h_peak = min(int(row["best_rank"]), int(k_row["kw_peak"]))
            h_streams = float(np.log1p(k_row["kw_streams"]))
        else:
            h_countries = l_countries
            h_days = l_apps
            h_top10 = 0
            h_peak = int(row["best_rank"])
            h_streams = 0.0

        tier = classify_tier(
            art,
            int(row["num_countries"]),
            int(row["best_rank"]),
            int(row["sources_count"]),
            h_countries,
            h_days,
            h_top10,
            h_peak,
            int(row["tracks_count"]),
        )
        status, reason = diagnose_momentum_and_decay(
            float(row["avg_rank_delta"]),
            int(row["best_rank"]),
            int(row["num_countries"]),
            h_countries,
            h_days,
            float(row["market_news_tone"]),
            float(row["fx_30d_pct"]),
        )
        tiers.append(tier)
        statuses.append(status)
        reasons.append(reason)
        genres.append(genre)
        h_days_list.append(h_days)
        h_top10_list.append(h_top10)
        h_peak_list.append(h_peak)
        h_streams_log.append(h_streams)

    grouped["hist_total_days"] = h_days_list
    grouped["hist_top10_days"] = h_top10_list
    grouped["hist_best_peak"] = h_peak_list
    grouped["hist_streams_log"] = h_streams_log
    grouped["tier_level"] = tiers
    grouped["tier_label"] = grouped["tier_level"].map(TIER_LABELS)
    grouped["primary_genre"] = genres
    grouped["momentum_status"] = statuses
    grouped["decay_reason"] = reasons

    raw_score = (
        (101 - grouped["best_rank"].clip(upper=100)) * 0.45
        + grouped["avg_rank_delta"].clip(-20, 30) * 1.1
        + grouped["num_countries"] * 12.0
        + grouped["sources_count"] * 5.0
    )
    grouped["momentum_score"] = raw_score.clip(0, 100).round(2)
    return grouped


def compute_and_save_artist_levels() -> int:
    """Calcula os níveis mais recentes dos artistas e salva na tabela `artist_levels`."""
    df = build_feature_matrix()
    if df.empty:
        return 0

    latest_date = df["snapshot_date"].max()
    latest = df[df["snapshot_date"] == latest_date].copy()
    latest["explanation_json"] = json.dumps({"status": "baseline_tiering"})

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

    return upsert_dataframe("artist_levels", out)
