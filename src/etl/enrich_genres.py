"""Enriquecimento gratuito de gêneros musicais via Apple Music RSS + iTunes Search API."""

import time
import httpx
from src.db.store import get_connection
from src.etl.normalize import clean_artist_name

DEFAULT_COUNTRY_GENRE = {
    "KR": "K-Pop",
    "JP": "J-Pop",
    "TH": "T-Pop / Asian Pop",
}


def fetch_itunes_genre(artist_name: str, country: str = "US") -> str | None:
    """Consulta primaryGenreName gratuito na iTunes Search API (sem API key)."""
    url = "https://itunes.apple.com/search"
    params = {
        "term": artist_name,
        "entity": "musicArtist",
        "country": country.lower(),
        "limit": 1,
    }
    try:
        with httpx.Client(timeout=8.0) as client:
            r = client.get(url, params=params)
            if r.status_code != 200:
                return None
            results = r.json().get("results", [])
            if results:
                return results[0].get("primaryGenreName")
    except Exception:
        return None
    return None


def enrich_missing_genres(max_itunes_lookups: int = 45) -> int:
    """Propaga gêneros já coletados do Apple RSS e consulta iTunes para top artistas sem gênero."""
    con = get_connection()
    try:
        # 1. Propagar gêneros já conhecidos no próprio chart_entries (ex: Apple RSS)
        known_rows = con.execute(
            """
            SELECT artist_name, primary_genre
            FROM chart_entries
            WHERE primary_genre IS NOT NULL AND TRIM(primary_genre) <> ''
            """
        ).fetchdf()

        artist_genre_map: dict[str, str] = {}
        for _, r in known_rows.iterrows():
            key = clean_artist_name(str(r["artist_name"])).lower()
            artist_genre_map.setdefault(key, str(r["primary_genre"]))

        # 2. Buscar top artistas atuais sem gênero para consultar iTunes Search
        missing_df = con.execute(
            """
            SELECT artist_name, country_code, MIN(rank) AS best_rank
            FROM chart_entries
            WHERE primary_genre IS NULL
            GROUP BY 1, 2
            ORDER BY best_rank ASC
            """
        ).fetchdf()

        lookups = 0
        for _, r in missing_df.iterrows():
            raw_artist = str(r["artist_name"])
            key = clean_artist_name(raw_artist).lower()
            if key in artist_genre_map:
                continue
            if lookups >= max_itunes_lookups:
                break
            genre = fetch_itunes_genre(clean_artist_name(raw_artist), str(r["country_code"]))
            lookups += 1
            if genre:
                artist_genre_map[key] = genre
            time.sleep(0.25)

        # 3. Aplicar no chart_entries onde primary_genre ainda está nulo
        null_rows = con.execute(
            "SELECT DISTINCT artist_name, country_code FROM chart_entries WHERE primary_genre IS NULL"
        ).fetchdf()

        updated = 0
        for _, r in null_rows.iterrows():
            raw_artist = str(r["artist_name"])
            country = str(r["country_code"])
            key = clean_artist_name(raw_artist).lower()
            genre = artist_genre_map.get(key) or DEFAULT_COUNTRY_GENRE.get(country, "Pop")
            con.execute(
                """
                UPDATE chart_entries
                SET primary_genre = ?
                WHERE artist_name = ? AND country_code = ? AND primary_genre IS NULL
                """,
                [genre, raw_artist, country],
            )
            updated += 1

        return updated
    finally:
        con.close()


if __name__ == "__main__":
    n = enrich_missing_genres()
    print(f"Gêneros enriquecidos para {n} pares (artista, país).")
