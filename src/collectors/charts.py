"""Coletores de charts musicais para Coreia do Sul (KR), Japão (JP) e Tailândia (TH)."""

from datetime import date
from io import StringIO
import time
import httpx
import pandas as pd
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

VALID_COUNTRIES = {"kr", "jp", "th"}


def fetch_kworb_daily(country_code: str, timeout: float = 20.0) -> pd.DataFrame:
    """Extrai o chart diário do Spotify por país via Kworb.net."""
    code = country_code.lower()
    if code not in VALID_COUNTRIES:
        raise ValueError(f"País inválido: {country_code}. Use kr, jp ou th.")

    url = f"https://kworb.net/spotify/country/{code}_daily.html"
    with httpx.Client(headers=HEADERS, timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()

    tables = pd.read_html(StringIO(resp.text))
    if not tables:
        return pd.DataFrame()

    raw = tables[0].copy()
    records = []
    today = date.today()

    for _, row in raw.iterrows():
        rank_val = pd.to_numeric(row.get("Pos"), errors="coerce")
        if pd.isna(rank_val):
            continue

        artist_title = str(row.get("Artist and Title", "")).strip()
        if " - " in artist_title:
            artist_name, track_title = artist_title.split(" - ", 1)
        else:
            artist_name, track_title = "Unknown", artist_title

        streams_val = pd.to_numeric(
            str(row.get("Streams", "")).replace(",", ""), errors="coerce"
        )
        prev_raw = str(row.get("P+", "")).strip()
        prev_rank = int(rank_val) + int(prev_raw) if prev_raw.lstrip("+-").isdigit() else None

        records.append(
            {
                "snapshot_date": today,
                "country_code": code.upper(),
                "source": "kworb_spotify",
                "rank": int(rank_val),
                "prev_rank": prev_rank,
                "track_title": track_title.strip(),
                "artist_name": artist_name.strip(),
                "streams_or_points": float(streams_val) if pd.notna(streams_val) else None,
                "primary_genre": None,
            }
        )

    return pd.DataFrame(records)


def _get_with_retry(url: str, timeout: float = 25.0, attempts: int = 3) -> httpx.Response:
    """Executa GET com retentativas exponenciais para falhas transitórias."""
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            with httpx.Client(headers=HEADERS, timeout=timeout, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp
        except Exception as exc:
            last_exc = exc
            if attempt < attempts - 1:
                time.sleep(2 * (attempt + 1))
    assert last_exc is not None
    raise last_exc


def fetch_apple_music_rss(
    country_code: str, limit: int = 50, timeout: float = 25.0
) -> pd.DataFrame:
    """Extrai Top Songs oficial via Apple Music RSS Marketing Tools (sem API key)."""
    code = country_code.lower()
    if code not in VALID_COUNTRIES:
        raise ValueError(f"País inválido: {country_code}. Use kr, jp ou th.")

    url = f"https://rss.applemarketingtools.com/api/v2/{code}/music/most-played/{limit}/songs.json"
    resp = _get_with_retry(url, timeout=timeout)
    payload = resp.json()

    results = payload.get("feed", {}).get("results", [])
    today = date.today()
    records = []
    for idx, item in enumerate(results, start=1):
        genres_list = item.get("genres") or []
        genre_names = [
            g.get("name", "")
            for g in genres_list
            if isinstance(g, dict) and g.get("name") and g.get("name") != "Music"
        ]
        records.append(
            {
                "snapshot_date": today,
                "country_code": code.upper(),
                "source": "apple_rss",
                "rank": idx,
                "prev_rank": None,
                "track_title": item.get("name", "").strip(),
                "artist_name": item.get("artistName", "").strip(),
                "streams_or_points": None,
                "primary_genre": genre_names[0] if genre_names else None,
            }
        )
    return pd.DataFrame(records)


def fetch_billboard_japan(
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
    timeout: float = 25.0,
) -> pd.DataFrame:
    """Extrai o Billboard Japan Hot 100 (atual ou data histórica)."""
    base = "https://www.billboard-japan.com/charts/detail?a=hot100"
    url = f"{base}&year={year}&month={month:02d}&day={day:02d}" if all([year, month, day]) else base

    resp = _get_with_retry(url, timeout=timeout)
    soup = BeautifulSoup(resp.text, "lxml")
    snap_date = date(year, month, day) if all([year, month, day]) else date.today()
    records = []

    for row in [tr for tr in soup.select("tr") if tr.select_one("td.rank_td")]:
        rank_spans = row.select("td.rank_td span")
        title_el = row.select_one("p.musuc_title, p.musictitle")
        artist_el = row.select_one("p.artist_name")
        if not (rank_spans and title_el and artist_el):
            continue

        rank_num = pd.to_numeric(rank_spans[0].get_text(strip=True), errors="coerce")
        if pd.isna(rank_num):
            continue

        prev_rank = None
        if len(rank_spans) > 1:
            prev_val = pd.to_numeric(rank_spans[1].get_text(strip=True), errors="coerce")
            if pd.notna(prev_val):
                prev_rank = int(prev_val)

        points_el = row.select_one("div.scoreTable p.num")
        points_val = None
        if points_el:
            pts = pd.to_numeric(points_el.get_text(strip=True).replace(",", ""), errors="coerce")
            if pd.notna(pts):
                points_val = float(pts)

        records.append(
            {
                "snapshot_date": snap_date,
                "country_code": "JP",
                "source": "billboard_jp",
                "rank": int(rank_num),
                "prev_rank": prev_rank,
                "track_title": title_el.get_text(strip=True),
                "artist_name": artist_el.get_text(strip=True),
                "streams_or_points": points_val,
                "primary_genre": None,
            }
        )

    return pd.DataFrame(records)
