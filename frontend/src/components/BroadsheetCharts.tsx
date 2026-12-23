"use client";

import { ParentSize } from "@visx/responsive";
import { Group } from "@visx/group";
import { LinePath, Bar } from "@visx/shape";
import { scaleLinear, scaleBand } from "@visx/scale";
import { AxisBottom, AxisLeft } from "@visx/axis";
import type { ShapDriver } from "@/lib/api";

const COUNTRY_COLORS: Record<string, string> = {
  KR: "#0B4F6C",
  JP: "#9E2A2B",
  TH: "#B5651D",
};

interface HistoryPoint {
  snapshot_date: string;
  country_code: string;
  source: string;
  rank: number;
  track_title: string;
}

export function ArtistTrajectoryChart({ history }: { history: HistoryPoint[] }) {
  if (!history.length) {
    return (
      <div className="h-56 flex items-center justify-center border border-[#C9C2B2] text-xs font-mono-num text-[#57534E]">
        SEM SÉRIE HISTÓRICA SUFICIENTE PARA TRAÇAR CURVA
      </div>
    );
  }

  // Melhor rank por (país, data)
  const byCountryDate = new Map<string, Map<string, number>>();
  const allDates = new Set<string>();
  for (const pt of history) {
    allDates.add(pt.snapshot_date);
    if (!byCountryDate.has(pt.country_code)) {
      byCountryDate.set(pt.country_code, new Map());
    }
    const prev = byCountryDate.get(pt.country_code)!.get(pt.snapshot_date);
    if (prev === undefined || pt.rank < prev) {
      byCountryDate.get(pt.country_code)!.set(pt.snapshot_date, pt.rank);
    }
  }

  const sortedDates = Array.from(allDates).sort();
  const series = Array.from(byCountryDate.entries()).map(([country, dateMap]) => ({
    country,
    points: sortedDates
      .filter((d) => dateMap.has(d))
      .map((d) => ({
        idx: sortedDates.indexOf(d),
        date: d,
        rank: dateMap.get(d)!,
      })),
  }));

  return (
    <div className="border border-[#C9C2B2] bg-[#FAF8F4] p-4">
      <div className="flex items-center justify-between mb-2">
        <span className="text-[11px] uppercase tracking-widest font-semibold text-[#57534E]">
          Trajetória nos Charts (Rank #1 no topo)
        </span>
        <div className="flex gap-3 text-[11px] font-mono-num">
          {series.map((s) => (
            <span key={s.country} className="flex items-center gap-1.5">
              <span
                className="inline-block w-2.5 h-2.5"
                style={{ backgroundColor: COUNTRY_COLORS[s.country] ?? "#121212" }}
              />
              {s.country}
            </span>
          ))}
        </div>
      </div>

      <div className="h-52 w-full">
        <ParentSize>
          {({ width, height }) => {
            if (width < 50 || height < 50) return null;
            const margin = { top: 12, right: 16, bottom: 28, left: 36 };
            const innerW = width - margin.left - margin.right;
            const innerH = height - margin.top - margin.bottom;

            const xScale = scaleLinear<number>({
              domain: [0, Math.max(1, sortedDates.length - 1)],
              range: [0, innerW],
            });

            // Invertido: rank 1 no topo, rank 100 na base
            const yScale = scaleLinear<number>({
              domain: [100, 1],
              range: [innerH, 0],
            });

            return (
              <svg width={width} height={height}>
                <Group left={margin.left} top={margin.top}>
                  {[1, 25, 50, 75, 100].map((tick) => (
                    <line
                      key={tick}
                      x1={0}
                      x2={innerW}
                      y1={yScale(tick)}
                      y2={yScale(tick)}
                      stroke="#E2DDD1"
                      strokeDasharray={tick === 1 ? undefined : "2,2"}
                    />
                  ))}

                  {series.map((s) => (
                    <g key={s.country}>
                      <LinePath
                        data={s.points}
                        x={(d) => xScale(d.idx)}
                        y={(d) => yScale(Math.min(100, d.rank))}
                        stroke={COUNTRY_COLORS[s.country] ?? "#121212"}
                        strokeWidth={2}
                      />
                      {s.points.map((pt) => (
                        <circle
                          key={`${s.country}-${pt.date}`}
                          cx={xScale(pt.idx)}
                          cy={yScale(Math.min(100, pt.rank))}
                          r={3.5}
                          fill={COUNTRY_COLORS[s.country] ?? "#121212"}
                        />
                      ))}
                    </g>
                  ))}

                  <AxisLeft
                    scale={yScale}
                    tickValues={[1, 25, 50, 75, 100]}
                    stroke="#121212"
                    tickStroke="#121212"
                    tickFormat={(v) => `#${v}`}
                    tickLabelProps={() => ({
                      fill: "#57534E",
                      fontSize: 10,
                      fontFamily: "var(--font-ibm-mono)",
                      textAnchor: "end",
                      dy: "0.33em",
                    })}
                  />

                  <AxisBottom
                    top={innerH}
                    scale={xScale}
                    numTicks={Math.min(sortedDates.length, 5)}
                    stroke="#121212"
                    tickStroke="#121212"
                    tickFormat={(v) => {
                      const idx = Math.round(Number(v));
                      const d = sortedDates[idx];
                      return d ? d.slice(5) : "";
                    }}
                    tickLabelProps={() => ({
                      fill: "#57534E",
                      fontSize: 10,
                      fontFamily: "var(--font-ibm-mono)",
                      textAnchor: "middle",
                    })}
                  />
                </Group>
              </svg>
            );
          }}
        </ParentSize>
      </div>
    </div>
  );
}

const FEATURE_LABELS: Record<string, string> = {
  best_rank: "Melhor Posição",
  avg_rank: "Posição Média",
  max_zscore: "Força Relativa (Z-Score)",
  avg_rank_delta: "Aceleração no Chart",
  sources_count: "Presença Multi-Fonte",
  tracks_count: "Faixas Simultâneas",
  num_countries: "Alcance Cross-Border",
  gdp_pcap_ppp: "PIB per capita (PPP)",
  internet_users_pct: "Conectividade (%)",
  fx_30d_pct: "Variação Cambial 30d",
  market_news_count: "Volume de Notícias",
  market_news_tone: "Tom da Mídia (GDELT)",
};

export function ShapDriversChart({ drivers }: { drivers: ShapDriver[] }) {
  if (!drivers.length) {
    return (
      <div className="border border-[#C9C2B2] p-4 text-xs font-mono-num text-[#57534E]">
        EXPLICABILIDADE SHAP INDISPONÍVEL PARA ESTE REGISTRO.
      </div>
    );
  }

  const maxAbs = Math.max(0.2, ...drivers.map((d) => Math.abs(d.impact)));

  return (
    <div className="border border-[#C9C2B2] bg-[#FAF8F4] p-4">
      <div className="text-[11px] uppercase tracking-widest font-semibold text-[#57534E] mb-3">
        Drivers de Decisão (LightGBM + SHAP)
      </div>
      <div className="h-36 w-full">
        <ParentSize>
          {({ width, height }) => {
            if (width < 80 || height < 50) return null;
            const margin = { top: 6, right: 48, bottom: 8, left: 150 };
            const innerW = width - margin.left - margin.right;
            const innerH = height - margin.top - margin.bottom;

            const yScale = scaleBand<string>({
              domain: drivers.map((d) => d.feature),
              range: [0, innerH],
              padding: 0.28,
            });

            const xScale = scaleLinear<number>({
              domain: [-maxAbs, maxAbs],
              range: [0, innerW],
            });

            const zeroX = xScale(0);

            return (
              <svg width={width} height={height}>
                <Group left={margin.left} top={margin.top}>
                  <line
                    x1={zeroX}
                    x2={zeroX}
                    y1={0}
                    y2={innerH}
                    stroke="#121212"
                    strokeWidth={1}
                  />
                  {drivers.map((d) => {
                    const barY = yScale(d.feature) ?? 0;
                    const barH = yScale.bandwidth();
                    const xVal = xScale(d.impact);
                    const barX = d.impact >= 0 ? zeroX : xVal;
                    const barW = Math.max(2, Math.abs(xVal - zeroX));
                    const positive = d.impact >= 0;

                    return (
                      <g key={d.feature}>
                        <text
                          x={-8}
                          y={barY + barH / 2}
                          dy="0.35em"
                          textAnchor="end"
                          fontSize={11}
                          fill="#121212"
                          fontFamily="var(--font-ibm-sans)"
                        >
                          {FEATURE_LABELS[d.feature] ?? d.feature}
                        </text>
                        <Bar
                          x={barX}
                          y={barY}
                          width={barW}
                          height={barH}
                          fill={positive ? "#0B4F6C" : "#9E2A2B"}
                        />
                        <text
                          x={innerW + 6}
                          y={barY + barH / 2}
                          dy="0.35em"
                          fontSize={11}
                          fontFamily="var(--font-ibm-mono)"
                          fill={positive ? "#0B4F6C" : "#9E2A2B"}
                        >
                          {positive ? "+" : ""}
                          {d.impact.toFixed(2)}
                        </text>
                      </g>
                    );
                  })}
                </Group>
              </svg>
            );
          }}
        </ParentSize>
      </div>
    </div>
  );
}
