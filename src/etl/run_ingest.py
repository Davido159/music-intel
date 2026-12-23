"""Pipeline de ingestão diária: Charts (KR, JP, TH) + Economia + Notícias GDELT."""

from datetime import date
import pandas as pd

from src.collectors.charts import (
    fetch_apple_music_rss,
    fetch_billboard_japan,
    fetch_kworb_daily,
)
from src.collectors.economy import fetch_fx_momentum, fetch_world_bank_indicators
from src.collectors.news import fetch_gdelt_music_buzz
from src.db.store import save_raw_parquet, upsert_dataframe


def run_charts_ingest() -> int:
    today_str = date.today().isoformat()
    frames: list[pd.DataFrame] = []

    for code in ("kr", "jp", "th"):
        for name, fn in [
            (f"kworb_{code}", lambda c=code: fetch_kworb_daily(c)),
            (f"apple_{code}", lambda c=code: fetch_apple_music_rss(c, limit=50)),
        ]:
            try:
                df = fn()
                if not df.empty:
                    save_raw_parquet(df, "charts", f"{today_str}_{name}")
                    frames.append(df)
                    print(f"[OK] {name}: {len(df)} registros")
            except Exception as exc:
                print(f"[AVISO] Falha em {name}: {exc}")

    try:
        bb_df = fetch_billboard_japan()
        if not bb_df.empty:
            save_raw_parquet(bb_df, "charts", f"{today_str}_billboard_jp")
            frames.append(bb_df)
            print(f"[OK] billboard_jp: {len(bb_df)} registros")
    except Exception as exc:
        print(f"[AVISO] Falha em billboard_jp: {exc}")

    if not frames:
        return 0
    combined = pd.concat(frames, ignore_index=True)
    return upsert_dataframe("chart_entries", combined)


def run_economy_ingest() -> int:
    today_str = date.today().isoformat()
    frames: list[pd.DataFrame] = []

    for name, fn in [
        ("world_bank", fetch_world_bank_indicators),
        ("fx_momentum", fetch_fx_momentum),
    ]:
        try:
            df = fn()
            if not df.empty:
                save_raw_parquet(df, "economy", f"{today_str}_{name}")
                frames.append(df)
                print(f"[OK] {name}: {len(df)} indicadores")
        except Exception as exc:
            print(f"[AVISO] Falha em {name}: {exc}")

    if not frames:
        return 0
    combined = pd.concat(frames, ignore_index=True)
    return upsert_dataframe("economy_indicators", combined)


def run_news_ingest() -> int:
    import time

    today_str = date.today().isoformat()
    queries = [("Korean music", "KR"), ("Japanese music", "JP"), ("Thailand music", "TH")]
    frames: list[pd.DataFrame] = []

    for idx, (term, country) in enumerate(queries):
        if idx > 0:
            time.sleep(5.5)
        try:
            df = fetch_gdelt_music_buzz(term, country, days=14)
            if not df.empty:
                frames.append(df)
                print(f"[OK] GDELT '{term}' ({country}): {df['article_count'].iloc[0]} artigos")
        except Exception as exc:
            print(f"[AVISO] Falha GDELT '{term}': {repr(exc)}")

    if not frames:
        return 0
    combined = pd.concat(frames, ignore_index=True)
    save_raw_parquet(combined, "news", f"{today_str}_gdelt")
    return upsert_dataframe("news_signals", combined)


def main() -> None:
    print("=== Asia Music Intel: Ingestão Inicial ===")
    charts_n = run_charts_ingest()
    econ_n = run_economy_ingest()
    news_n = run_news_ingest()
    print(f"=== Concluído: {charts_n} charts | {econ_n} economia | {news_n} notícias ===")


if __name__ == "__main__":
    main()
