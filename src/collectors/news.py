"""Coletor de sinais de notícias e sentimento (GDELT DOC 2.0 + fallback Google News RSS)."""

from datetime import date, timedelta
import json
import time
from urllib.parse import quote_plus
import httpx
import pandas as pd
from bs4 import BeautifulSoup
from gdeltdoc import Filters, GdeltDoc

RSS_LOCALE = {
    "KR": ("ko", "KR", "KR:ko"),
    "JP": ("ja", "JP", "JP:ja"),
    "TH": ("th", "TH", "TH:th"),
}


def _fetch_google_news_rss(query_term: str, country_code: str) -> pd.DataFrame:
    """Fallback gratuito via Google News RSS sem limite rígido de requisições."""
    hl, gl, ceid = RSS_LOCALE.get(country_code.upper(), ("en", "US", "US:en"))
    url = (
        f"https://news.google.com/rss/search?q={quote_plus(query_term)}"
        f"&hl={hl}&gl={gl}&ceid={ceid}"
    )
    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "xml")
    items = soup.find_all("item")
    headlines = [
        {
            "title": item.title.get_text(strip=True) if item.title else "",
            "url": item.link.get_text(strip=True) if item.link else "",
            "seendate": item.pubDate.get_text(strip=True) if item.pubDate else "",
            "domain": item.source.get_text(strip=True) if item.source else "Google News",
        }
        for item in items[:5]
    ]
    return pd.DataFrame(
        [
            {
                "snapshot_date": date.today(),
                "country_code": country_code.upper(),
                "query_term": query_term,
                "article_count": len(items),
                "avg_tone": 0.0,
                "top_headlines_json": json.dumps(headlines, ensure_ascii=False),
            }
        ]
    )


def fetch_gdelt_music_buzz(
    query_term: str,
    country_code: str,
    days: int = 14,
) -> pd.DataFrame:
    """Coleta volume de notícias e tom médio no GDELT, com fallback para Google News RSS."""
    end_dt = date.today()
    start_dt = end_dt - timedelta(days=days)

    f = Filters(
        keyword=query_term,
        start_date=start_dt.isoformat(),
        end_date=end_dt.isoformat(),
    )
    gd = GdeltDoc()

    try:
        articles = gd.article_search(f)
        time.sleep(5.5)
        tone_timeline = gd.timeline_search("tone", f)
    except Exception:
        return _fetch_google_news_rss(query_term, country_code)

    article_count = len(articles) if articles is not None and not articles.empty else 0
    avg_tone = (
        float(tone_timeline["Average Tone"].mean())
        if tone_timeline is not None
        and not tone_timeline.empty
        and "Average Tone" in tone_timeline.columns
        else 0.0
    )

    headlines = []
    if article_count > 0:
        cols = [c for c in ["title", "url", "seendate", "domain"] if c in articles.columns]
        headlines = articles[cols].head(5).to_dict(orient="records")

    return pd.DataFrame(
        [
            {
                "snapshot_date": end_dt,
                "country_code": country_code.upper(),
                "query_term": query_term,
                "article_count": int(article_count),
                "avg_tone": round(avg_tone, 4),
                "top_headlines_json": json.dumps(headlines, ensure_ascii=False),
            }
        ]
    )
