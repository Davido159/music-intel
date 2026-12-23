"""Coletor histórico profundo: Billboard Japan (26 semanas) + Kworb Totais Históricos (KR, JP, TH)."""

from datetime import date, timedelta
from io import StringIO
import time
import httpx
import pandas as pd

from src.collectors.charts import HEADERS, fetch_billboard_japan
from src.db.store import get_connection, save_raw_parquet, upsert_dataframe
from src.etl.normalize import clean_artist_name


def _recent_chart_mondays(weeks: int = 26) -> list[date]:
    """Retorna as últimas N segundas-feiras (data oficial de edição do Billboard Japan)."""
    today = date.today()
    days_since_mon = today.weekday() % 7
    last_mon = today - timedelta(days=days_since_mon)
    return [last_mon - timedelta(weeks=i) for i in range(0, weeks)]


def backfill_billboard_japan(weeks: int = 26, delay_sec: float = 0.8) -> int:
    """Baixa edições históricas do Billboard Japan Hot 100 ainda não salvas no DuckDB."""
    con = get_connection()
    existing_dates = set(
        row[0]
        for row in con.execute(
            "SELECT DISTINCT snapshot_date FROM chart_entries WHERE source = 'billboard_jp'"
        ).fetchall()
    )
    con.close()

    total_inserted = 0
    for target_date in _recent_chart_mondays(weeks):
        if target_date in existing_dates:
            continue

        try:
            df = fetch_billboard_japan(target_date.year, target_date.month, target_date.day)
            if not df.empty:
                save_raw_parquet(df, "charts", f"{target_date.isoformat()}_billboard_jp")
                n = upsert_dataframe("chart_entries", df)
                total_inserted += n
                print(f"[OK] billboard_jp {target_date}: {n} registros")
        except Exception as exc:
            print(f"[AVISO] Erro em billboard_jp {target_date}: {exc}")

        time.sleep(delay_sec)

    return total_inserted


def backfill_kworb_historical_totals() -> int:
    """Extrai o histórico acumulado multi-ano do Kworb (KR, JP, TH) por artista."""
    all_rows = []
    for code in ("kr", "jp", "th"):
        url = f"https://kworb.net/spotify/country/{code}_daily_totals.html"
        try:
            with httpx.Client(headers=HEADERS, timeout=25.0, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
            tables = pd.read_html(StringIO(resp.text))
            if not tables:
                continue
            df = tables[0].copy()
            save_raw_parquet(df, "history", f"kworb_{code}_daily_totals")

            df["artist_raw"] = df["Artist and Title"].astype(str).apply(
                lambda s: s.split(" - ", 1)[0] if " - " in s else s
            )
            df["canonical_artist"] = df["artist_raw"].map(clean_artist_name)
            df["Days"] = pd.to_numeric(df.get("Days"), errors="coerce").fillna(0).astype(int)
            df["T10"] = pd.to_numeric(df.get("T10"), errors="coerce").fillna(0).astype(int)
            df["Pk"] = pd.to_numeric(df.get("Pk"), errors="coerce").fillna(200).astype(int)
            df["Total"] = pd.to_numeric(df.get("Total"), errors="coerce").fillna(0.0)

            agg = (
                df.groupby("canonical_artist", as_index=False)
                .agg(
                    tracks_in_history=("Artist and Title", "nunique"),
                    total_days=("Days", "sum"),
                    top10_days=("T10", "sum"),
                    best_peak=("Pk", "min"),
                    total_streams=("Total", "sum"),
                )
            )
            agg["country_code"] = code.upper()
            agg["updated_at"] = pd.Timestamp.now("UTC")
            agg = agg.rename(columns={"canonical_artist": "artist_name"})
            all_rows.append(
                agg[
                    [
                        "country_code",
                        "artist_name",
                        "tracks_in_history",
                        "total_days",
                        "top10_days",
                        "best_peak",
                        "total_streams",
                        "updated_at",
                    ]
                ]
            )
            print(f"[OK] kworb_totals {code.upper()}: {len(agg)} artistas históricos ({len(df)} faixas)")
        except Exception as exc:
            print(f"[AVISO] Falha kworb_totals {code}: {exc}")

    if not all_rows:
        return 0
    combined = pd.concat(all_rows, ignore_index=True)
    return upsert_dataframe("artist_historical_totals", combined)


if __name__ == "__main__":
    n_bb = backfill_billboard_japan(weeks=26)
    n_kw = backfill_kworb_historical_totals()
    print(f"Backfill profundo concluído: {n_bb} linhas Billboard JP | {n_kw} perfis históricos KR/JP/TH.")
