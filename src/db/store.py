"""Camada de persistência local em DuckDB + snapshots Parquet para ML."""

from pathlib import Path
import duckdb
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = ROOT_DIR / "data" / "processed" / "asia_music.duckdb"
SCHEMA_PATH = ROOT_DIR / "src" / "db" / "schema.sql"
RAW_DIR = ROOT_DIR / "data" / "raw"

ALLOWED_TABLES = frozenset(
    {
        "artists",
        "tracks",
        "chart_entries",
        "news_signals",
        "economy_indicators",
        "artist_levels",
        "analyst_watchlist",
        "artist_historical_totals",
    }
)


def get_connection() -> duckdb.DuckDBPyConnection:
    """Abre conexão com o DuckDB local e garante que as tabelas e colunas existem."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    # Migrações leves idempotentes para bancos já existentes
    con.execute("ALTER TABLE chart_entries ADD COLUMN IF NOT EXISTS primary_genre TEXT")
    con.execute("ALTER TABLE artist_levels ADD COLUMN IF NOT EXISTS primary_genre TEXT")
    con.execute("ALTER TABLE artist_levels ADD COLUMN IF NOT EXISTS momentum_status TEXT")
    con.execute("ALTER TABLE artist_levels ADD COLUMN IF NOT EXISTS decay_reason TEXT")
    return con


def save_raw_parquet(df: pd.DataFrame, category: str, name: str) -> Path | None:
    """Salva snapshot bruto em Parquet para reprocessamento e treino de ML."""
    if df.empty:
        return None
    target_dir = RAW_DIR / category
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{name}.parquet"
    df.to_parquet(out_path, index=False)
    return out_path


def upsert_dataframe(table_name: str, df: pd.DataFrame) -> int:
    """Insere ou atualiza registros no DuckDB evitando duplicatas pela chave primária."""
    if table_name not in ALLOWED_TABLES:
        raise ValueError(f"Tabela não permitida: {table_name}")
    if df.empty:
        return 0
    con = get_connection()
    try:
        con.register("incoming_df", df)
        con.execute(f"INSERT OR REPLACE INTO {table_name} SELECT * FROM incoming_df")
        return len(df)
    finally:
        con.close()
