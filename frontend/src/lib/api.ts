export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export interface ShapDriver {
  feature: string;
  impact: number;
  value: number;
}

export interface ArtistSummary {
  snapshot_date: string;
  artist_name: string;
  tier_level: number;
  tier_label: string;
  momentum_score: number;
  countries_active: string[];
  rise_probability: number | null;
  top_drivers: ShapDriver[];
  primary_genre: string;
  momentum_status: string;
  decay_reason: string | null;
  in_watchlist: boolean;
}

export interface MarketPulseResponse {
  hot_tracks: {
    track_title: string;
    artist_name: string;
    country_code: string;
    source: string;
    rank: number;
    prev_rank: number | null;
    rank_gain: number;
    streams_or_points: number | null;
    primary_genre: string;
  }[];
  genres_by_country: {
    country_code: string;
    genre: string;
    entries_count: number;
  }[];
  falling_artists: {
    artist_name: string;
    tier_level: number;
    tier_label: string;
    momentum_score: number;
    countries_active: string;
    primary_genre: string;
    decay_reason: string;
  }[];
}

export interface ArtistDetail extends ArtistSummary {
  history: {
    snapshot_date: string;
    country_code: string;
    source: string;
    rank: number;
    track_title: string;
  }[];
  tracks: {
    track_title: string;
    country_code: string;
    source: string;
    best_rank: number;
    appearances: number;
  }[];
}

export interface OverviewResponse {
  tiers: { tier_level: number; tier_label: string; count: number }[];
  markets: {
    country_code: string;
    chart_rows: number;
    unique_artists: number;
    sources_count: number;
    latest_date: string;
  }[];
  news: {
    country_code: string;
    query_term: string;
    article_count: number;
    avg_tone: number;
    headlines: { title: string; url: string; seendate: string; domain: string }[];
  }[];
}

export interface EconomyResponse {
  countries: Record<
    string,
    Record<string, { name: string; period: string; value: number | null; source: string }>
  >;
  chart_stats: Record<string, { distinct_tracks: number; distinct_artists: number }>;
}

export interface WatchlistResponse {
  items: {
    artist_name: string;
    added_at: string;
    initial_tier: number;
    current_tier: number;
    tier_label: string;
    initial_momentum: number;
    current_momentum: number;
    countries_active: string[];
    xp_earned: number;
    notes: string | null;
  }[];
  scout_xp: number;
  rank: { title: string; level: number; next_xp: number | null };
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<T>;
}
