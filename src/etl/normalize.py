"""Normalização multilíngue de nomes de artistas (KR, JP, TH, EN)."""

import json
import re
import unicodedata
import pandas as pd
from rapidfuzz import fuzz

from src.db.store import get_connection, upsert_dataframe

FEAT_SPLIT_RE = re.compile(r"\s+(?:feat\.?|ft\.?|with|x|&|,)\s+", re.IGNORECASE)
PAREN_RE = re.compile(r"\s*[\(\[].*?[\)\]]")


def clean_artist_name(raw_name: str) -> str:
    """Normaliza Unicode, remove sufixos de feat/parênteses e limpa espaços."""
    if not raw_name:
        return "Unknown"
    text = unicodedata.normalize("NFKC", str(raw_name)).strip()
    text = PAREN_RE.sub("", text)
    primary = FEAT_SPLIT_RE.split(text)[0].strip()
    return primary or text


def build_artist_catalog(similarity_threshold: int = 90) -> int:
    """Agrupa variações de nomes de artistas nos charts e popula a tabela `artists`."""
    con = get_connection()
    df = con.execute(
        """
        SELECT DISTINCT artist_name, country_code
        FROM chart_entries
        WHERE artist_name IS NOT NULL AND TRIM(artist_name) <> ''
        """
    ).fetchdf()
    con.close()

    if df.empty:
        return 0

    df["cleaned"] = df["artist_name"].map(clean_artist_name)
    canonical_map: dict[str, dict] = {}

    for _, row in df.iterrows():
        cleaned = row["cleaned"]
        raw = row["artist_name"]
        country = row["country_code"]
        key_lower = cleaned.lower()

        matched_key = None
        if key_lower in canonical_map:
            matched_key = key_lower
        else:
            for existing_key in canonical_map:
                if fuzz.ratio(key_lower, existing_key) >= similarity_threshold:
                    matched_key = existing_key
                    break

        if matched_key is None:
            canonical_map[key_lower] = {
                "artist_id": f"art_{abs(hash(key_lower)) % 10_000_000:07d}",
                "canonical_name": cleaned,
                "mbid": None,
                "origin_country": country,
                "aliases": {raw},
                "countries": {country},
            }
        else:
            canonical_map[matched_key]["aliases"].add(raw)
            canonical_map[matched_key]["countries"].add(country)

    records = [
        {
            "artist_id": entry["artist_id"],
            "canonical_name": entry["canonical_name"],
            "mbid": entry["mbid"],
            "origin_country": (
                entry["origin_country"] if len(entry["countries"]) == 1 else "MULTI"
            ),
            "aliases_json": json.dumps(sorted(entry["aliases"]), ensure_ascii=False),
            "created_at": pd.Timestamp.now("UTC"),
        }
        for entry in canonical_map.values()
    ]

    artists_df = pd.DataFrame(records)
    return upsert_dataframe("artists", artists_df)


if __name__ == "__main__":
    n = build_artist_catalog()
    print(f"Catálogo de artistas normalizado: {n} artistas salvos.")
