-- Schema compatível com DuckDB (local/ML) e PostgreSQL (Supabase/Neon)

CREATE TABLE IF NOT EXISTS artists (
    artist_id TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    mbid TEXT,
    origin_country TEXT,
    aliases_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tracks (
    track_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    artist_id TEXT NOT NULL,
    raw_artist TEXT NOT NULL,
    genres_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chart_entries (
    snapshot_date DATE NOT NULL,
    country_code TEXT NOT NULL,      -- 'KR', 'JP', 'TH'
    source TEXT NOT NULL,            -- 'kworb_spotify', 'apple_rss', 'billboard_jp'
    rank INTEGER NOT NULL,
    prev_rank INTEGER,
    track_title TEXT NOT NULL,
    artist_name TEXT NOT NULL,
    streams_or_points DOUBLE,
    primary_genre TEXT,
    PRIMARY KEY (snapshot_date, country_code, source, rank)
);

CREATE TABLE IF NOT EXISTS news_signals (
    snapshot_date DATE NOT NULL,
    country_code TEXT NOT NULL,
    query_term TEXT NOT NULL,
    article_count INTEGER NOT NULL,
    avg_tone DOUBLE,
    top_headlines_json TEXT,
    PRIMARY KEY (snapshot_date, country_code, query_term)
);

CREATE TABLE IF NOT EXISTS economy_indicators (
    period TEXT NOT NULL,            -- Ano ('2024') ou Data ('2026-11-26')
    country_code TEXT NOT NULL,      -- 'KR', 'JP', 'TH'
    indicator_code TEXT NOT NULL,
    indicator_name TEXT NOT NULL,
    value DOUBLE,
    source TEXT NOT NULL,            -- 'world_bank', 'yfinance'
    PRIMARY KEY (period, country_code, indicator_code)
);

CREATE TABLE IF NOT EXISTS artist_levels (
    snapshot_date DATE NOT NULL,
    artist_name TEXT NOT NULL,
    tier_level INTEGER NOT NULL,     -- 1: Radar, 2: Nacional, 3: Regional, 4: Mainstream
    tier_label TEXT NOT NULL,
    momentum_score DOUBLE NOT NULL,
    countries_active TEXT NOT NULL,  -- ex: 'KR,TH'
    explanation_json TEXT,
    primary_genre TEXT,
    momentum_status TEXT,            -- 'Em Ascensão', 'Estável', 'Em Queda'
    decay_reason TEXT,
    PRIMARY KEY (snapshot_date, artist_name)
);

CREATE TABLE IF NOT EXISTS analyst_watchlist (
    artist_name TEXT PRIMARY KEY,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    initial_tier INTEGER NOT NULL,
    initial_momentum DOUBLE NOT NULL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS artist_historical_totals (
    country_code TEXT NOT NULL,      -- 'KR', 'JP', 'TH'
    artist_name TEXT NOT NULL,
    tracks_in_history INTEGER NOT NULL,
    total_days INTEGER NOT NULL,
    top10_days INTEGER NOT NULL,
    best_peak INTEGER NOT NULL,
    total_streams DOUBLE NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (country_code, artist_name)
);
