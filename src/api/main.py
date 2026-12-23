"""API FastAPI servindo níveis, recomendações ML/SHAP, economia, notícias e Watchlist."""

import json
import os
from typing import Any
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.db.store import get_connection
from src.etl.normalize import clean_artist_name

IS_PROD = os.getenv("ENV", "development").lower() == "production"

app = FastAPI(
    title="Asia Music Intel API",
    description="Inteligência musical e geoeconômica para Coreia do Sul, Japão e Tailândia.",
    version="0.2.0",
    docs_url=None if IS_PROD else "/docs",
    redoc_url=None,
    openapi_url=None if IS_PROD else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


class WatchlistAddRequest(BaseModel):
    artist_name: str = Field(min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=500)


def _parse_explanation(raw_json: str | None) -> dict[str, Any]:
    if not raw_json:
        return {"rise_probability": None, "top_drivers": []}
    try:
        data = json.loads(raw_json)
        return {
            "rise_probability": data.get("rise_probability"),
            "top_drivers": data.get("top_drivers", []),
        }
    except Exception:
        return {"rise_probability": None, "top_drivers": []}


def _analyst_rank(xp: int) -> dict[str, Any]:
    if xp >= 500:
        return {"title": "Analista Sênior", "level": 4, "next_xp": None}
    if xp >= 250:
        return {"title": "Curador Regional", "level": 3, "next_xp": 500}
    if xp >= 100:
        return {"title": "Scout", "level": 2, "next_xp": 250}
    return {"title": "Ouvinte", "level": 1, "next_xp": 100}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    con = get_connection()
    try:
        tiers = con.execute(
            """
            SELECT tier_level, tier_label, COUNT(*) AS count
            FROM artist_levels
            WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM artist_levels)
            GROUP BY 1, 2
            ORDER BY 1
            """
        ).fetchdf()

        markets = con.execute(
            """
            SELECT
                country_code,
                COUNT(*) AS chart_rows,
                COUNT(DISTINCT artist_name) AS unique_artists,
                COUNT(DISTINCT source) AS sources_count,
                MAX(snapshot_date) AS latest_date
            FROM chart_entries
            GROUP BY 1
            ORDER BY 1
            """
        ).fetchdf()

        news = con.execute(
            """
            SELECT country_code, query_term, article_count, avg_tone, top_headlines_json
            FROM news_signals
            WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM news_signals)
            ORDER BY country_code
            """
        ).fetchdf()

        news_items = []
        for _, row in news.iterrows():
            headlines = []
            try:
                headlines = json.loads(row["top_headlines_json"] or "[]")
            except Exception:
                headlines = []
            news_items.append(
                {
                    "country_code": row["country_code"],
                    "query_term": row["query_term"],
                    "article_count": int(row["article_count"]),
                    "avg_tone": float(row["avg_tone"] or 0.0),
                    "headlines": headlines,
                }
            )

        return {
            "tiers": tiers.to_dict(orient="records"),
            "markets": [
                {
                    "country_code": r["country_code"],
                    "chart_rows": int(r["chart_rows"]),
                    "unique_artists": int(r["unique_artists"]),
                    "sources_count": int(r["sources_count"]),
                    "latest_date": str(r["latest_date"]),
                }
                for _, r in markets.iterrows()
            ],
            "news": news_items,
        }
    finally:
        con.close()


@app.get("/api/artists")
def list_artists(
    country: str | None = Query(default=None, pattern="^(KR|JP|TH)$", description="KR, JP ou TH"),
    tier: int | None = Query(default=None, ge=1, le=4),
    genre: str | None = Query(default=None, max_length=60),
    status: str | None = Query(default=None, max_length=30),
    search: str | None = Query(default=None, max_length=100),
    sort: str = Query(default="momentum", pattern="^(momentum|rise_prob|tier)$"),
    limit: int = Query(default=80, ge=1, le=400),
) -> dict[str, Any]:
    con = get_connection()
    try:
        df = con.execute(
            """
            SELECT
                al.snapshot_date,
                al.artist_name,
                al.tier_level,
                al.tier_label,
                al.momentum_score,
                al.countries_active,
                al.explanation_json,
                al.primary_genre,
                al.momentum_status,
                al.decay_reason,
                CASE WHEN aw.artist_name IS NOT NULL THEN TRUE ELSE FALSE END AS in_watchlist
            FROM artist_levels al
            LEFT JOIN analyst_watchlist aw ON al.artist_name = aw.artist_name
            WHERE al.snapshot_date = (SELECT MAX(snapshot_date) FROM artist_levels)
            """
        ).fetchdf()
    finally:
        con.close()

    if df.empty:
        return {"items": [], "total": 0}

    records = []
    for _, row in df.iterrows():
        countries_str = str(row["countries_active"])
        row_genre = str(row["primary_genre"] or "Asian Pop")
        row_status = str(row["momentum_status"] or "Estável")
        if country and country.upper() not in countries_str.split(","):
            continue
        if tier is not None and int(row["tier_level"]) != tier:
            continue
        if genre and genre.lower() not in row_genre.lower():
            continue
        if status and status.lower() != row_status.lower():
            continue
        if search and search.lower() not in str(row["artist_name"]).lower():
            continue

        exp = _parse_explanation(row["explanation_json"])
        records.append(
            {
                "snapshot_date": str(row["snapshot_date"]),
                "artist_name": row["artist_name"],
                "tier_level": int(row["tier_level"]),
                "tier_label": row["tier_label"],
                "momentum_score": float(row["momentum_score"]),
                "countries_active": countries_str.split(","),
                "rise_probability": exp["rise_probability"],
                "top_drivers": exp["top_drivers"],
                "primary_genre": row_genre,
                "momentum_status": row_status,
                "decay_reason": row["decay_reason"] if row["decay_reason"] is not None else None,
                "in_watchlist": bool(row["in_watchlist"]),
            }
        )

    if sort == "rise_prob":
        records.sort(
            key=lambda x: (x["rise_probability"] or 0.0, x["momentum_score"]),
            reverse=True,
        )
    elif sort == "tier":
        records.sort(
            key=lambda x: (x["tier_level"], x["momentum_score"]),
            reverse=True,
        )
    else:
        records.sort(key=lambda x: x["momentum_score"], reverse=True)

    return {"items": records[:limit], "total": len(records)}


@app.get("/api/artists/{artist_name}")
def get_artist_detail(artist_name: str) -> dict[str, Any]:
    con = get_connection()
    try:
        level_df = con.execute(
            """
            SELECT al.*, CASE WHEN aw.artist_name IS NOT NULL THEN TRUE ELSE FALSE END AS in_watchlist
            FROM artist_levels al
            LEFT JOIN analyst_watchlist aw ON al.artist_name = aw.artist_name
            WHERE LOWER(al.artist_name) = LOWER(?)
            ORDER BY al.snapshot_date DESC
            LIMIT 1
            """,
            [artist_name],
        ).fetchdf()

        if level_df.empty:
            raise HTTPException(status_code=404, detail="Artista não encontrado.")

        row = level_df.iloc[0]
        canonical = str(row["artist_name"])

        charts_df = con.execute(
            """
            SELECT snapshot_date, country_code, source, rank, prev_rank, track_title, artist_name, streams_or_points
            FROM chart_entries
            ORDER BY snapshot_date ASC, rank ASC
            """
        ).fetchdf()

        charts_df["cleaned"] = charts_df["artist_name"].map(clean_artist_name)
        artist_charts = charts_df[charts_df["cleaned"].str.lower() == canonical.lower()].copy()

        tracks_summary = (
            artist_charts.groupby(["track_title", "country_code", "source"], as_index=False)
            .agg(best_rank=("rank", "min"), appearances=("snapshot_date", "nunique"))
            .sort_values("best_rank")
            .head(15)
        )

        history = [
            {
                "snapshot_date": str(r["snapshot_date"]),
                "country_code": r["country_code"],
                "source": r["source"],
                "rank": int(r["rank"]),
                "track_title": r["track_title"],
            }
            for _, r in artist_charts.iterrows()
        ]

        exp = _parse_explanation(row["explanation_json"])
        return {
            "artist_name": canonical,
            "tier_level": int(row["tier_level"]),
            "tier_label": row["tier_label"],
            "momentum_score": float(row["momentum_score"]),
            "countries_active": str(row["countries_active"]).split(","),
            "rise_probability": exp["rise_probability"],
            "top_drivers": exp["top_drivers"],
            "primary_genre": str(row["primary_genre"] or "Asian Pop"),
            "momentum_status": str(row["momentum_status"] or "Estável"),
            "decay_reason": row["decay_reason"] if row["decay_reason"] is not None else None,
            "in_watchlist": bool(row["in_watchlist"]),
            "history": history,
            "tracks": tracks_summary.to_dict(orient="records"),
        }
    finally:
        con.close()


@app.get("/api/market-pulse")
def get_market_pulse(country: str | None = Query(default=None, pattern="^(KR|JP|TH)$")) -> dict[str, Any]:
    """Retorna músicas mais em alta, gêneros dominantes e quedas explicadas."""
    con = get_connection()
    try:
        where_country = "AND country_code = ?" if country else ""
        params = [country] if country else []

        hot_tracks_df = con.execute(
            f"""
            SELECT
                track_title,
                artist_name,
                country_code,
                source,
                rank,
                prev_rank,
                COALESCE(prev_rank - rank, 0) AS rank_gain,
                streams_or_points,
                COALESCE(primary_genre, 'Asian Pop') AS primary_genre
            FROM chart_entries
            WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM chart_entries)
            {where_country}
            ORDER BY
                CASE WHEN prev_rank IS NOT NULL AND prev_rank - rank > 0 THEN 0 ELSE 1 END,
                (COALESCE(prev_rank - rank, 0) * 2 + (101 - LEAST(rank, 100))) DESC,
                rank ASC
            LIMIT 30
            """,
            params,
        ).fetchdf()

        genres_df = con.execute(
            f"""
            SELECT
                country_code,
                COALESCE(primary_genre, 'Asian Pop') AS genre,
                COUNT(*) AS entries_count
            FROM chart_entries
            WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM chart_entries)
            {where_country}
            GROUP BY 1, 2
            ORDER BY 1, 3 DESC
            """,
            params,
        ).fetchdf()

        falling_df = con.execute(
            """
            SELECT
                artist_name,
                tier_level,
                tier_label,
                momentum_score,
                countries_active,
                COALESCE(primary_genre, 'Asian Pop') AS primary_genre,
                decay_reason
            FROM artist_levels
            WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM artist_levels)
              AND momentum_status = 'Em Queda'
              AND decay_reason IS NOT NULL
            ORDER BY tier_level DESC, momentum_score DESC
            LIMIT 15
            """
        ).fetchdf()
    finally:
        con.close()

    return {
        "hot_tracks": [
            {
                "track_title": r["track_title"],
                "artist_name": r["artist_name"],
                "country_code": r["country_code"],
                "source": r["source"],
                "rank": int(r["rank"]),
                "prev_rank": int(r["prev_rank"]) if r["prev_rank"] is not None else None,
                "rank_gain": int(r["rank_gain"]),
                "streams_or_points": float(r["streams_or_points"]) if r["streams_or_points"] is not None else None,
                "primary_genre": r["primary_genre"],
            }
            for _, r in hot_tracks_df.iterrows()
        ],
        "genres_by_country": genres_df.to_dict(orient="records"),
        "falling_artists": falling_df.to_dict(orient="records"),
    }


@app.get("/api/economy")
def get_economy_comparison() -> dict[str, Any]:
    con = get_connection()
    try:
        econ_df = con.execute(
            """
            SELECT country_code, indicator_code, indicator_name, period, value, source
            FROM economy_indicators
            ORDER BY country_code, indicator_code, period DESC
            """
        ).fetchdf()

        chart_stats = con.execute(
            """
            SELECT
                country_code,
                COUNT(DISTINCT track_title) AS distinct_tracks,
                COUNT(DISTINCT artist_name) AS distinct_artists,
                AVG(rank) AS avg_rank
            FROM chart_entries
            GROUP BY 1
            """
        ).fetchdf()
    finally:
        con.close()

    latest_by_country: dict[str, dict[str, Any]] = {"KR": {}, "JP": {}, "TH": {}}
    if not econ_df.empty:
        latest = econ_df.groupby(["country_code", "indicator_code"], as_index=False).first()
        for _, r in latest.iterrows():
            c = str(r["country_code"])
            latest_by_country.setdefault(c, {})[str(r["indicator_code"])] = {
                "name": r["indicator_name"],
                "period": r["period"],
                "value": float(r["value"]) if r["value"] is not None else None,
                "source": r["source"],
            }

    stats_map = {
        str(r["country_code"]): {
            "distinct_tracks": int(r["distinct_tracks"]),
            "distinct_artists": int(r["distinct_artists"]),
        }
        for _, r in chart_stats.iterrows()
    }

    return {"countries": latest_by_country, "chart_stats": stats_map}


@app.get("/api/watchlist")
def get_watchlist() -> dict[str, Any]:
    con = get_connection()
    try:
        df = con.execute(
            """
            SELECT
                aw.artist_name,
                aw.added_at,
                aw.initial_tier,
                aw.initial_momentum,
                aw.notes,
                al.tier_level AS current_tier,
                al.tier_label,
                al.momentum_score AS current_momentum,
                al.countries_active
            FROM analyst_watchlist aw
            LEFT JOIN artist_levels al
              ON LOWER(aw.artist_name) = LOWER(al.artist_name)
             AND al.snapshot_date = (SELECT MAX(snapshot_date) FROM artist_levels)
            ORDER BY aw.added_at DESC
            """
        ).fetchdf()
    finally:
        con.close()

    items = []
    total_xp = 0
    for _, r in df.iterrows():
        init_tier = int(r["initial_tier"])
        curr_tier = int(r["current_tier"]) if r["current_tier"] is not None else init_tier
        tier_gain = max(0, curr_tier - init_tier)
        # Bônus de Scout: descobrir Nível 1 dá 35 XP base + 80 XP por cada salto de nível
        item_xp = (35 if init_tier == 1 else 15) + (tier_gain * 80)
        total_xp += item_xp
        items.append(
            {
                "artist_name": r["artist_name"],
                "added_at": str(r["added_at"]),
                "initial_tier": init_tier,
                "current_tier": curr_tier,
                "tier_label": r["tier_label"] or "",
                "initial_momentum": float(r["initial_momentum"]),
                "current_momentum": float(r["current_momentum"] or r["initial_momentum"]),
                "countries_active": str(r["countries_active"] or "").split(","),
                "xp_earned": item_xp,
                "notes": r["notes"],
            }
        )

    return {
        "items": items,
        "scout_xp": total_xp,
        "rank": _analyst_rank(total_xp),
    }


@app.post("/api/watchlist")
def add_to_watchlist(payload: WatchlistAddRequest) -> dict[str, str]:
    con = get_connection()
    try:
        artist_df = con.execute(
            """
            SELECT artist_name, tier_level, momentum_score
            FROM artist_levels
            WHERE LOWER(artist_name) = LOWER(?)
            ORDER BY snapshot_date DESC
            LIMIT 1
            """,
            [payload.artist_name],
        ).fetchdf()
        if artist_df.empty:
            raise HTTPException(status_code=404, detail="Artista não encontrado.")

        row = artist_df.iloc[0]
        con.execute(
            """
            INSERT OR REPLACE INTO analyst_watchlist (artist_name, initial_tier, initial_momentum, notes)
            VALUES (?, ?, ?, ?)
            """,
            [
                str(row["artist_name"]),
                int(row["tier_level"]),
                float(row["momentum_score"]),
                payload.notes,
            ],
        )
        return {"status": "saved", "artist_name": str(row["artist_name"])}
    finally:
        con.close()


@app.delete("/api/watchlist/{artist_name}")
def remove_from_watchlist(artist_name: str) -> dict[str, str]:
    con = get_connection()
    try:
        con.execute("DELETE FROM analyst_watchlist WHERE LOWER(artist_name) = LOWER(?)", [artist_name])
        return {"status": "deleted", "artist_name": artist_name}
    finally:
        con.close()
