"use client";

import { useCallback, useEffect, useState } from "react";
import {
  apiFetch,
  type ArtistDetail,
  type ArtistSummary,
  type EconomyResponse,
  type MarketPulseResponse,
  type OverviewResponse,
  type WatchlistResponse,
} from "@/lib/api";
import { ArtistsTable } from "@/components/ArtistsTable";
import {
  ArtistTrajectoryChart,
  ShapDriversChart,
} from "@/components/BroadsheetCharts";
import { CommandMenu } from "@/components/CommandMenu";
import { Bookmark, BookmarkCheck, ExternalLink } from "lucide-react";

type TabId = "radar" | "market" | "economy" | "scout";

const COUNTRY_NAMES: Record<string, string> = {
  KR: "Coreia do Sul",
  JP: "Japão",
  TH: "Tailândia",
};

const COUNTRY_ACCENT: Record<string, string> = {
  KR: "text-[#0B4F6C]",
  JP: "text-[#9E2A2B]",
  TH: "text-[#B5651D]",
};

function safeExternalUrl(rawUrl: string): string | null {
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "https:" || parsed.protocol === "http:"
      ? parsed.toString()
      : null;
  } catch {
    return null;
  }
}

export default function HomePage() {
  const [tab, setTab] = useState<TabId>("radar");
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [artists, setArtists] = useState<ArtistSummary[]>([]);
  const [economy, setEconomy] = useState<EconomyResponse | null>(null);
  const [marketPulse, setMarketPulse] = useState<MarketPulseResponse | null>(null);
  const [watchlist, setWatchlist] = useState<WatchlistResponse | null>(null);

  const [countryFilter, setCountryFilter] = useState<string | null>(null);
  const [tierFilter, setTierFilter] = useState<number | null>(null);
  const [sortMode, setSortMode] = useState<"momentum" | "rise_prob">("momentum");
  const [selectedArtist, setSelectedArtist] = useState<string | null>(null);
  const [detail, setDetail] = useState<ArtistDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBaseData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ sort: sortMode, limit: "250" });
      if (countryFilter) params.set("country", countryFilter);
      if (tierFilter !== null) params.set("tier", String(tierFilter));

      const pulseParams = countryFilter ? `?country=${countryFilter}` : "";
      const [ov, art, ec, mp, wl] = await Promise.all([
        apiFetch<OverviewResponse>("/api/overview"),
        apiFetch<{ items: ArtistSummary[]; total: number }>(
          `/api/artists?${params.toString()}`
        ),
        apiFetch<EconomyResponse>("/api/economy"),
        apiFetch<MarketPulseResponse>(`/api/market-pulse${pulseParams}`),
        apiFetch<WatchlistResponse>("/api/watchlist"),
      ]);

      setOverview(ov);
      setArtists(art.items);
      setEconomy(ec);
      setMarketPulse(mp);
      setWatchlist(wl);

      if (art.items.length > 0 && !selectedArtist) {
        setSelectedArtist(art.items[0].artist_name);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Falha ao conectar na API FastAPI (verifique se está rodando na porta 8000)."
      );
    } finally {
      setLoading(false);
    }
  }, [countryFilter, tierFilter, sortMode, selectedArtist]);

  useEffect(() => {
    loadBaseData();
  }, [loadBaseData]);

  useEffect(() => {
    if (!selectedArtist) return;
    apiFetch<ArtistDetail>(
      `/api/artists/${encodeURIComponent(selectedArtist)}`
    )
      .then(setDetail)
      .catch(() => setDetail(null));
  }, [selectedArtist]);

  const handleToggleWatchlist = useCallback(
    async (artist: ArtistSummary) => {
      try {
        if (artist.in_watchlist) {
          await apiFetch(
            `/api/watchlist/${encodeURIComponent(artist.artist_name)}`,
            { method: "DELETE" }
          );
        } else {
          await apiFetch("/api/watchlist", {
            method: "POST",
            body: JSON.stringify({ artist_name: artist.artist_name }),
          });
        }
        await loadBaseData();
        if (selectedArtist === artist.artist_name) {
          const updated = await apiFetch<ArtistDetail>(
            `/api/artists/${encodeURIComponent(artist.artist_name)}`
          );
          setDetail(updated);
        }
      } catch (err) {
        console.error(err);
      }
    },
    [loadBaseData, selectedArtist]
  );

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-8 py-6">
      {/* Masthead Editorial */}
      <header className="border-b-2 border-[#121212] pb-4 mb-6">
        <div className="flex flex-wrap items-center justify-between gap-3 text-[11px] font-mono-num uppercase tracking-widest text-[#57534E] border-b border-[#C9C2B2] pb-2 mb-3">
          <span>Edição Analítica · Mercados Asiáticos (KR · JP · TH)</span>
          <div className="flex items-center gap-4">
            {watchlist && (
              <span>
                Patente Scout:{" "}
                <strong className="text-[#121212]">
                  {watchlist.rank.title}
                </strong>{" "}
                ({watchlist.scout_xp} XP)
              </span>
            )}
            <CommandMenu
              artists={artists}
              onFilterCountry={setCountryFilter}
              onFilterTier={setTierFilter}
              onSelectArtist={setSelectedArtist}
              onSwitchTab={setTab}
            />
          </div>
        </div>

        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h1 className="font-editorial text-4xl sm:text-5xl font-bold tracking-tight leading-none">
              ASIA MUSIC INTEL
            </h1>
            <p className="text-sm text-[#57534E] mt-2 max-w-2xl">
              Observatório de difusão musical, sentimento de mídia (GDELT) e
              indicadores macroeconômicos com classificação por níveis e
              previsão explicável (LightGBM + SHAP).
            </p>
          </div>

          <nav className="flex flex-wrap border border-[#121212] bg-[#FAF8F4]">
            {[
              { id: "radar", label: "01. Radar & Raio-X" },
              { id: "market", label: "02. Músicas & Gêneros" },
              { id: "economy", label: "03. Geoeconomia" },
              {
                id: "scout",
                label: `04. Scout (${watchlist?.items.length ?? 0})`,
              },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id as TabId)}
                className={`px-4 py-2 text-xs font-mono-num uppercase tracking-wider border-r last:border-r-0 border-[#121212] transition-colors ${
                  tab === item.id
                    ? "bg-[#121212] text-[#F4F1EA] font-semibold"
                    : "hover:bg-[#ECE7DC]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      {error && (
        <div className="border-2 border-[#9E2A2B] bg-[#FAF8F4] p-4 mb-6 text-sm">
          <p className="font-semibold text-[#9E2A2B]">
            Erro de conexão com o backend
          </p>
          <p className="font-mono-num text-xs mt-1 text-[#57534E]">{error}</p>
        </div>
      )}

      {/* Faixa de Resumo dos 3 Mercados */}
      {overview && (
        <section className="grid grid-cols-1 md:grid-cols-3 border border-[#C9C2B2] bg-[#FAF8F4] mb-6">
          {overview.markets.map((m, idx) => {
            const newsItem = overview.news.find(
              (n) => n.country_code === m.country_code
            );
            return (
              <div
                key={m.country_code}
                className={`p-4 ${
                  idx < overview.markets.length - 1
                    ? "border-b md:border-b-0 md:border-r border-[#C9C2B2]"
                    : ""
                }`}
              >
                <div className="flex items-baseline justify-between">
                  <span
                    className={`font-mono-num text-xs font-bold uppercase tracking-widest ${
                      COUNTRY_ACCENT[m.country_code] ?? ""
                    }`}
                  >
                    {m.country_code} · {COUNTRY_NAMES[m.country_code] ?? m.country_code}
                  </span>
                  <span className="font-mono-num text-[11px] text-[#57534E]">
                    {m.sources_count} fontes
                  </span>
                </div>
                <div className="mt-2 flex items-baseline gap-4">
                  <span className="font-editorial text-3xl font-bold font-mono-num">
                    {m.unique_artists}
                  </span>
                  <span className="text-xs text-[#57534E]">
                    artistas mapeados ({m.chart_rows} entradas)
                  </span>
                </div>
                {newsItem && (
                  <div className="mt-2 pt-2 border-t border-[#E2DDD1] text-[11px] font-mono-num text-[#57534E] flex justify-between">
                    <span>Mídia: {newsItem.article_count} artigos</span>
                    <span>Tom: {newsItem.avg_tone.toFixed(2)}</span>
                  </div>
                )}
              </div>
            );
          })}
        </section>
      )}

      {/* VISÃO 1: RADAR EDITORIAL + RAIO-X DO ARTISTA */}
      {tab === "radar" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Coluna Esquerda: Filtros + Tabela Densa */}
          <div className="lg:col-span-7 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border border-[#C9C2B2] bg-[#ECE7DC] p-3">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-mono-num uppercase text-[#57534E] mr-1">
                  País:
                </span>
                {[null, "KR", "JP", "TH"].map((c) => (
                  <button
                    key={c ?? "ALL"}
                    type="button"
                    onClick={() => setCountryFilter(c)}
                    className={`px-2.5 py-1 text-xs font-mono-num border ${
                      countryFilter === c
                        ? "border-[#121212] bg-[#121212] text-[#F4F1EA]"
                        : "border-[#C9C2B2] bg-[#FAF8F4] hover:border-[#121212]"
                    }`}
                  >
                    {c ?? "TODOS"}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-mono-num uppercase text-[#57534E] mr-1">
                  Nível:
                </span>
                {[null, 1, 2, 3, 4].map((t) => (
                  <button
                    key={t ?? "ALL"}
                    type="button"
                    onClick={() => setTierFilter(t)}
                    className={`px-2 py-1 text-xs font-mono-num border ${
                      tierFilter === t
                        ? "border-[#121212] bg-[#121212] text-[#F4F1EA]"
                        : "border-[#C9C2B2] bg-[#FAF8F4] hover:border-[#121212]"
                    }`}
                  >
                    {t === null ? "TODOS" : `N${t}`}
                  </button>
                ))}
              </div>

              <select
                value={sortMode}
                onChange={(e) =>
                  setSortMode(e.target.value as "momentum" | "rise_prob")
                }
                className="border border-[#C9C2B2] bg-[#FAF8F4] px-2 py-1 text-xs font-mono-num"
              >
                <option value="momentum">Ordenar: Momentum</option>
                <option value="rise_prob">Ordenar: P(Ascensão ML)</option>
              </select>
            </div>

            {loading ? (
              <div className="border border-[#C9C2B2] bg-[#FAF8F4] p-12 text-center font-mono-num text-xs text-[#57534E]">
                CARREGANDO DADOS DO OBSERVATÓRIO...
              </div>
            ) : (
              <ArtistsTable
                data={artists}
                selectedArtist={selectedArtist}
                onSelectArtist={setSelectedArtist}
                onToggleWatchlist={handleToggleWatchlist}
              />
            )}
          </div>

          {/* Coluna Direita: Raio-X Editorial + SHAP + Notícias */}
          <div className="lg:col-span-5 space-y-4">
            {detail ? (
              <div className="border border-[#121212] bg-[#FAF8F4] p-5 space-y-4">
                <div className="flex items-start justify-between gap-3 border-b border-[#C9C2B2] pb-3">
                  <div>
                    <div className="flex items-center gap-2 text-[11px] font-mono-num uppercase text-[#57534E]">
                      <span className="bg-[#121212] text-[#F4F1EA] px-1.5 py-0.5 font-semibold">
                        Nível {detail.tier_level}
                      </span>
                      <span>{detail.tier_label}</span>
                      <span>· {detail.primary_genre}</span>
                    </div>
                    <h2 className="font-editorial text-3xl font-bold mt-1">
                      {detail.artist_name}
                    </h2>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleToggleWatchlist(detail)}
                    className={`flex items-center gap-1.5 px-3 py-1.5 border text-xs font-mono-num ${
                      detail.in_watchlist
                        ? "border-[#121212] bg-[#121212] text-[#F4F1EA]"
                        : "border-[#121212] hover:bg-[#ECE7DC]"
                    }`}
                  >
                    {detail.in_watchlist ? (
                      <>
                        <BookmarkCheck className="w-3.5 h-3.5" /> Seguindo
                      </>
                    ) : (
                      <>
                        <Bookmark className="w-3.5 h-3.5" /> Seguir
                      </>
                    )}
                  </button>
                </div>

                <div className="grid grid-cols-3 border border-[#C9C2B2] bg-[#F4F1EA]">
                  <div className="p-3 border-r border-[#C9C2B2]">
                    <div className="text-[10px] uppercase tracking-wider text-[#57534E]">
                      Momentum
                    </div>
                    <div className="font-mono-num text-xl font-bold">
                      {detail.momentum_score.toFixed(1)}
                    </div>
                  </div>
                  <div className="p-3 border-r border-[#C9C2B2]">
                    <div className="text-[10px] uppercase tracking-wider text-[#57534E]">
                      P(Ascensão)
                    </div>
                    <div className="font-mono-num text-xl font-bold text-[#0B4F6C]">
                      {detail.rise_probability !== null
                        ? `${Math.round(detail.rise_probability * 100)}%`
                        : "—"}
                    </div>
                  </div>
                  <div className="p-3">
                    <div className="text-[10px] uppercase tracking-wider text-[#57534E]">
                      Mercados
                    </div>
                    <div className="font-mono-num text-sm font-bold mt-1">
                      {detail.countries_active.join(" · ")}
                    </div>
                  </div>
                </div>

                <ArtistTrajectoryChart history={detail.history} />
                <ShapDriversChart drivers={detail.top_drivers} />

                {detail.decay_reason && (
                  <div className="border-l-4 border-[#9E2A2B] bg-[#F4F1EA] p-3 text-xs">
                    <div className="font-mono-num uppercase text-[10px] font-bold text-[#9E2A2B]">
                      Diagnóstico de Queda ({detail.momentum_status})
                    </div>
                    <p className="mt-1 text-[#121212]">{detail.decay_reason}</p>
                  </div>
                )}

                <div>
                  <h3 className="text-[11px] uppercase tracking-widest font-semibold text-[#57534E] mb-2">
                    Faixas em Circulação nos Charts
                  </h3>
                  <div className="border border-[#C9C2B2] divide-y divide-[#E2DDD1] text-xs">
                    {detail.tracks.slice(0, 6).map((t, i) => (
                      <div
                        key={`${t.track_title}-${t.country_code}-${i}`}
                        className="flex items-center justify-between px-3 py-2"
                      >
                        <div className="truncate pr-2">
                          <span className="font-medium">{t.track_title}</span>
                          <span className="ml-2 font-mono-num text-[10px] text-[#57534E]">
                            {t.country_code} · {t.source}
                          </span>
                        </div>
                        <span className="font-mono-num font-semibold shrink-0">
                          Pico #{t.best_rank}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="border border-[#C9C2B2] bg-[#FAF8F4] p-8 text-center text-xs font-mono-num text-[#57534E]">
                SELECIONE UM ARTISTA NA TABELA PARA ABRIR O RAIO-X.
              </div>
            )}

            {/* Manchetes Locais */}
            {overview && (
              <div className="border border-[#C9C2B2] bg-[#FAF8F4] p-4 space-y-3">
                <h3 className="text-[11px] uppercase tracking-widest font-semibold text-[#57534E] border-b border-[#E2DDD1] pb-2">
                  Sinais de Mídia Recentes (GDELT / Google News)
                </h3>
                {overview.news.map((n) => (
                  <div key={n.country_code} className="space-y-1">
                    <div className="text-[11px] font-mono-num font-bold">
                      {n.country_code} · {n.query_term}
                    </div>
                    {n.headlines.slice(0, 2).map((h, idx) => {
                      const href = safeExternalUrl(h.url);
                      return href ? (
                        <a
                          key={idx}
                          href={href}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-start justify-between gap-2 text-xs text-[#121212] hover:underline py-0.5"
                        >
                          <span className="line-clamp-1">{h.title}</span>
                          <ExternalLink className="w-3 h-3 shrink-0 mt-0.5 text-[#57534E]" />
                        </a>
                      ) : (
                        <span
                          key={idx}
                          className="block text-xs text-[#57534E] line-clamp-1 py-0.5"
                        >
                          {h.title}
                        </span>
                      );
                    })}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* VISÃO 2: MÚSICAS MAIS EM ALTA, GÊNEROS & QUEDAS EXPLICADAS */}
      {tab === "market" && marketPulse && (
        <div className="space-y-6">
          {/* Gêneros Dominantes por País */}
          <div className="grid grid-cols-1 md:grid-cols-3 border border-[#121212] bg-[#FAF8F4]">
            {["KR", "JP", "TH"].map((c, idx) => {
              const items = marketPulse.genres_by_country
                .filter((g) => g.country_code === c)
                .slice(0, 6);
              const total = items.reduce((acc, g) => acc + g.entries_count, 0) || 1;
              return (
                <div
                  key={c}
                  className={`p-4 ${
                    idx < 2 ? "border-b md:border-b-0 md:border-r border-[#C9C2B2]" : ""
                  }`}
                >
                  <div
                    className={`font-mono-num text-xs font-bold uppercase tracking-widest mb-3 ${
                      COUNTRY_ACCENT[c] ?? ""
                    }`}
                  >
                    {c} · Gêneros em Alta
                  </div>
                  <div className="space-y-2">
                    {items.map((g) => {
                      const pct = Math.round((g.entries_count / total) * 100);
                      return (
                        <div key={g.genre} className="text-xs">
                          <div className="flex justify-between font-mono-num mb-0.5">
                            <span className="font-sans-ui font-medium">{g.genre}</span>
                            <span>
                              {g.entries_count} ({pct}%)
                            </span>
                          </div>
                          <div className="w-full h-1.5 bg-[#E2DDD1]">
                            <div
                              className="h-full bg-[#121212]"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Músicas Mais em Alta */}
            <div className="lg:col-span-7 border border-[#C9C2B2] bg-[#FAF8F4] overflow-x-auto">
              <div className="p-3 border-b-2 border-[#121212] bg-[#ECE7DC] flex justify-between items-center">
                <span className="text-xs font-mono-num uppercase tracking-wider font-bold">
                  Músicas Mais em Alta (Top Subidas & Pico)
                </span>
                <span className="text-[11px] font-mono-num text-[#57534E]">
                  {countryFilter ?? "KR + JP + TH"}
                </span>
              </div>
              <table className="w-full border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#C9C2B2] text-[10px] uppercase tracking-wider text-[#57534E]">
                    <th className="p-2.5 text-left">Música / Artista</th>
                    <th className="p-2.5 text-left">Gênero</th>
                    <th className="p-2.5 text-center">Mercado</th>
                    <th className="p-2.5 text-right">Rank</th>
                    <th className="p-2.5 text-right">Variação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2DDD1]">
                  {marketPulse.hot_tracks.map((t, idx) => (
                    <tr key={`${t.track_title}-${t.country_code}-${idx}`} className="hover:bg-[#F0ECE2]">
                      <td className="p-2.5">
                        <div className="font-medium text-[#121212]">{t.track_title}</div>
                        <div className="text-[11px] text-[#57534E]">{t.artist_name}</div>
                      </td>
                      <td className="p-2.5 font-mono-num text-[11px] text-[#57534E]">
                        {t.primary_genre}
                      </td>
                      <td className="p-2.5 text-center font-mono-num font-bold">
                        {t.country_code}
                      </td>
                      <td className="p-2.5 text-right font-mono-num font-bold">
                        #{t.rank}
                      </td>
                      <td className="p-2.5 text-right font-mono-num">
                        {t.rank_gain > 0 ? (
                          <span className="text-[#0B4F6C] font-bold">+{t.rank_gain}</span>
                        ) : t.rank_gain < 0 ? (
                          <span className="text-[#9E2A2B]">{t.rank_gain}</span>
                        ) : (
                          <span className="text-[#57534E]">=</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Quedas Explicadas */}
            <div className="lg:col-span-5 border border-[#C9C2B2] bg-[#FAF8F4]">
              <div className="p-3 border-b-2 border-[#121212] bg-[#ECE7DC]">
                <span className="text-xs font-mono-num uppercase tracking-wider font-bold text-[#9E2A2B]">
                  Radar de Quedas & Motivos (Chart Survival)
                </span>
              </div>
              <div className="divide-y divide-[#E2DDD1]">
                {marketPulse.falling_artists.map((fa) => (
                  <div
                    key={fa.artist_name}
                    onClick={() => {
                      setSelectedArtist(fa.artist_name);
                      setTab("radar");
                    }}
                    className="p-3 cursor-pointer hover:bg-[#F0ECE2]"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-sm">{fa.artist_name}</span>
                      <span className="font-mono-num text-[11px] px-1.5 py-0.5 border border-[#121212]">
                        N{fa.tier_level} · {fa.countries_active}
                      </span>
                    </div>
                    <div className="text-[11px] font-mono-num text-[#57534E] mt-0.5">
                      {fa.primary_genre} · Momentum {fa.momentum_score.toFixed(1)}
                    </div>
                    <p className="text-xs text-[#9E2A2B] mt-1">{fa.decay_reason}</p>
                  </div>
                ))}
                {marketPulse.falling_artists.length === 0 && (
                  <div className="p-6 text-center font-mono-num text-xs text-[#57534E]">
                    NENHUMA QUEDA ACENTUADA DETECTADA NESTE SNAPSHOT.
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* VISÃO 3: COMPARADOR GEOECONÔMICO */}
      {tab === "economy" && economy && (
        <div className="space-y-6">
          <div className="border border-[#121212] bg-[#FAF8F4] p-5">
            <h2 className="font-editorial text-2xl font-bold mb-1">
              Comparativo Macroeconômico & Dinâmica de Streaming
            </h2>
            <p className="text-xs text-[#57534E] mb-4">
              Cruzamento de indicadores estruturais (Banco Mundial) e câmbio de
              curto prazo (30d) com o volume de catálogo nos charts locais.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="border-b-2 border-[#121212] bg-[#ECE7DC] text-[11px] uppercase tracking-wider">
                    <th className="p-3 text-left">Indicador</th>
                    <th className="p-3 text-right text-[#0B4F6C]">
                      KR · Coreia
                    </th>
                    <th className="p-3 text-right text-[#9E2A2B]">
                      JP · Japão
                    </th>
                    <th className="p-3 text-right text-[#B5651D]">
                      TH · Tailândia
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2DDD1] font-mono-num text-xs">
                  {[
                    { code: "NY.GDP.PCAP.PP.CD", label: "PIB per capita (PPP, US$)" },
                    { code: "IT.NET.USER.ZS", label: "Usuários de Internet (%)" },
                    { code: "SP.URB.TOTL.IN.ZS", label: "População Urbana (%)" },
                    { code: "FP.CPI.TOTL.ZG", label: "Inflação Anual (%)" },
                  ].map((ind) => (
                    <tr key={ind.code}>
                      <td className="p-3 font-sans-ui font-medium">
                        {ind.label}
                      </td>
                      {["KR", "JP", "TH"].map((c) => {
                        const v = economy.countries[c]?.[ind.code]?.value;
                        return (
                          <td key={c} className="p-3 text-right">
                            {v !== null && v !== undefined
                              ? v.toLocaleString("pt-BR", {
                                  maximumFractionDigits: 2,
                                })
                              : "—"}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                  <tr>
                    <td className="p-3 font-sans-ui font-medium">
                      Faixas Únicas Mapeadas
                    </td>
                    {["KR", "JP", "TH"].map((c) => (
                      <td key={c} className="p-3 text-right font-bold">
                        {economy.chart_stats[c]?.distinct_tracks ?? 0}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="p-3 font-sans-ui font-medium">
                      Artistas Únicos Mapeados
                    </td>
                    {["KR", "JP", "TH"].map((c) => (
                      <td key={c} className="p-3 text-right font-bold">
                        {economy.chart_stats[c]?.distinct_artists ?? 0}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* VISÃO 3: MESA DO SCOUT (WATCHLIST & NÍVEL DO ANALISTA) */}
      {tab === "scout" && watchlist && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 border border-[#121212] bg-[#FAF8F4]">
            <div className="p-5 border-b md:border-b-0 md:border-r border-[#C9C2B2]">
              <div className="text-[11px] font-mono-num uppercase text-[#57534E]">
                Patente Atual
              </div>
              <div className="font-editorial text-3xl font-bold mt-1">
                {watchlist.rank.title}
              </div>
            </div>
            <div className="p-5 border-b md:border-b-0 md:border-r border-[#C9C2B2]">
              <div className="text-[11px] font-mono-num uppercase text-[#57534E]">
                Scout XP Acumulado
              </div>
              <div className="font-mono-num text-3xl font-bold mt-1">
                {watchlist.scout_xp} XP
              </div>
            </div>
            <div className="p-5">
              <div className="text-[11px] font-mono-num uppercase text-[#57534E]">
                Como Ganhar XP
              </div>
              <p className="text-xs text-[#57534E] mt-1">
                Seguir artistas no <strong>Nível 1 (Radar)</strong> rende +35
                XP. Cada salto de nível confirmado nas semanas seguintes rende
                +80 XP.
              </p>
            </div>
          </div>

          <div className="border border-[#C9C2B2] bg-[#FAF8F4] overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b-2 border-[#121212] bg-[#ECE7DC] text-[11px] uppercase tracking-wider">
                  <th className="p-3 text-left">Artista</th>
                  <th className="p-3 text-left">Nível Inicial → Atual</th>
                  <th className="p-3 text-right">Momentum</th>
                  <th className="p-3 text-right">XP Ganho</th>
                  <th className="p-3 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2DDD1]">
                {watchlist.items.map((item) => (
                  <tr key={item.artist_name}>
                    <td className="p-3 font-medium">{item.artist_name}</td>
                    <td className="p-3 font-mono-num text-xs">
                      N{item.initial_tier} → N{item.current_tier}{" "}
                      <span className="text-[#57534E]">({item.tier_label})</span>
                    </td>
                    <td className="p-3 text-right font-mono-num text-xs">
                      {item.initial_momentum.toFixed(1)} →{" "}
                      <strong>{item.current_momentum.toFixed(1)}</strong>
                    </td>
                    <td className="p-3 text-right font-mono-num text-xs font-bold text-[#0B4F6C]">
                      +{item.xp_earned} XP
                    </td>
                    <td className="p-3 text-right">
                      <button
                        type="button"
                        onClick={async () => {
                          await apiFetch(
                            `/api/watchlist/${encodeURIComponent(item.artist_name)}`,
                            { method: "DELETE" }
                          );
                          loadBaseData();
                        }}
                        className="px-2 py-1 border border-[#C9C2B2] text-xs font-mono-num hover:border-[#9E2A2B] hover:text-[#9E2A2B]"
                      >
                        Remover
                      </button>
                    </td>
                  </tr>
                ))}
                {watchlist.items.length === 0 && (
                  <tr>
                    <td
                      colSpan={5}
                      className="p-8 text-center font-mono-num text-xs text-[#57534E]"
                    >
                      SUA WATCHLIST ESTÁ VAZIA. CLIQUE NO ÍCONE DE MARCADOR NA
                      TABELA DO RADAR PARA SEGUIR UM ARTISTA.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
