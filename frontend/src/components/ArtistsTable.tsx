"use client";

import { useMemo, useState } from "react";
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  flexRender,
  createColumnHelper,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowUpDown, Bookmark, BookmarkCheck } from "lucide-react";
import type { ArtistSummary } from "@/lib/api";

const columnHelper = createColumnHelper<ArtistSummary>();

const COUNTRY_BADGE: Record<string, string> = {
  KR: "border-[#0B4F6C] text-[#0B4F6C]",
  JP: "border-[#9E2A2B] text-[#9E2A2B]",
  TH: "border-[#B5651D] text-[#B5651D]",
};

interface ArtistsTableProps {
  data: ArtistSummary[];
  selectedArtist: string | null;
  onSelectArtist: (name: string) => void;
  onToggleWatchlist: (artist: ArtistSummary) => void;
}

export function ArtistsTable({
  data,
  selectedArtist,
  onSelectArtist,
  onToggleWatchlist,
}: ArtistsTableProps) {
  const [sorting, setSorting] = useState<SortingState>([
    { id: "momentum_score", desc: true },
  ]);

  const columns = useMemo(
    () => [
      columnHelper.accessor("artist_name", {
        header: "Artista",
        cell: (info) => {
          const row = info.row.original;
          return (
            <div className="max-w-[200px]">
              <div className="font-medium text-[#121212] truncate">
                {info.getValue()}
              </div>
              <div className="text-[10px] font-mono-num text-[#57534E] truncate">
                {row.primary_genre} ·{" "}
                <span
                  className={
                    row.momentum_status === "Em Queda"
                      ? "text-[#9E2A2B] font-semibold"
                      : row.momentum_status === "Em Ascensão"
                      ? "text-[#0B4F6C] font-semibold"
                      : ""
                  }
                >
                  {row.momentum_status}
                </span>
              </div>
            </div>
          );
        },
      }),
      columnHelper.accessor("tier_level", {
        header: "Nível",
        cell: (info) => {
          const row = info.row.original;
          return (
            <span className="inline-flex items-center gap-1.5 font-mono-num text-[11px]">
              <span className="px-1.5 py-0.5 bg-[#121212] text-[#F4F1EA] font-semibold">
                N{row.tier_level}
              </span>
              <span className="text-[#57534E] hidden sm:inline">
                {row.tier_label}
              </span>
            </span>
          );
        },
      }),
      columnHelper.accessor("countries_active", {
        header: "Mercados",
        enableSorting: false,
        cell: (info) => (
          <div className="flex gap-1">
            {info.getValue().map((c) => (
              <span
                key={c}
                className={`px-1.5 py-0.2 border text-[10px] font-mono-num font-semibold ${
                  COUNTRY_BADGE[c] ?? "border-[#121212] text-[#121212]"
                }`}
              >
                {c}
              </span>
            ))}
          </div>
        ),
      }),
      columnHelper.accessor("momentum_score", {
        header: "Momentum",
        cell: (info) => {
          const val = info.getValue();
          return (
            <div className="flex items-center justify-end gap-2">
              <div className="w-16 h-1.5 bg-[#E2DDD1] hidden md:block">
                <div
                  className="h-full bg-[#121212]"
                  style={{ width: `${Math.min(100, val)}%` }}
                />
              </div>
              <span className="font-mono-num font-semibold text-xs w-11 text-right">
                {val.toFixed(1)}
              </span>
            </div>
          );
        },
      }),
      columnHelper.accessor("rise_probability", {
        header: "P(Ascensão ML)",
        cell: (info) => {
          const p = info.getValue();
          if (p === null || p === undefined) {
            return <span className="font-mono-num text-xs text-[#57534E]">—</span>;
          }
          const pct = Math.round(p * 100);
          return (
            <span
              className={`font-mono-num text-xs font-semibold ${
                pct >= 65 ? "text-[#0B4F6C]" : "text-[#57534E]"
              }`}
            >
              {pct}%
            </span>
          );
        },
      }),
      columnHelper.display({
        id: "actions",
        header: "Scout",
        cell: (info) => {
          const artist = info.row.original;
          return (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onToggleWatchlist(artist);
              }}
              title={
                artist.in_watchlist
                  ? "Remover da Watchlist"
                  : "Seguir na Watchlist"
              }
              className={`p-1 border transition-colors ${
                artist.in_watchlist
                  ? "border-[#121212] bg-[#121212] text-[#F4F1EA]"
                  : "border-[#C9C2B2] text-[#57534E] hover:border-[#121212] hover:text-[#121212]"
              }`}
            >
              {artist.in_watchlist ? (
                <BookmarkCheck className="w-3.5 h-3.5" />
              ) : (
                <Bookmark className="w-3.5 h-3.5" />
              )}
            </button>
          );
        },
      }),
    ],
    [onToggleWatchlist]
  );

  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="border border-[#C9C2B2] bg-[#FAF8F4] overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          {table.getHeaderGroups().map((hg) => (
            <tr key={hg.id} className="border-b-2 border-[#121212] bg-[#ECE7DC]">
              {hg.headers.map((header) => {
                const canSort = header.column.getCanSort();
                const isNumeric =
                  header.id === "momentum_score" ||
                  header.id === "rise_probability" ||
                  header.id === "actions";
                return (
                  <th
                    key={header.id}
                    onClick={
                      canSort
                        ? header.column.getToggleSortingHandler()
                        : undefined
                    }
                    className={`px-3 py-2.5 text-[11px] uppercase tracking-wider font-semibold text-[#121212] select-none ${
                      canSort ? "cursor-pointer hover:bg-[#E2DDD1]" : ""
                    } ${isNumeric ? "text-right" : "text-left"}`}
                  >
                    <span className="inline-flex items-center gap-1">
                      {flexRender(
                        header.column.columnDef.header,
                        header.getContext()
                      )}
                      {canSort && <ArrowUpDown className="w-3 h-3 opacity-50" />}
                    </span>
                  </th>
                );
              })}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => {
            const isSelected =
              selectedArtist?.toLowerCase() ===
              row.original.artist_name.toLowerCase();
            return (
              <tr
                key={row.id}
                onClick={() => onSelectArtist(row.original.artist_name)}
                className={`border-b border-[#E2DDD1] cursor-pointer transition-colors ${
                  isSelected
                    ? "bg-[#E7E0D0]"
                    : "hover:bg-[#F0ECE2]"
                }`}
              >
                {row.getVisibleCells().map((cell) => {
                  const isNumeric =
                    cell.column.id === "momentum_score" ||
                    cell.column.id === "rise_probability" ||
                    cell.column.id === "actions";
                  return (
                    <td
                      key={cell.id}
                      className={`px-3 py-2 ${isNumeric ? "text-right" : ""}`}
                    >
                      {flexRender(
                        cell.column.columnDef.cell,
                        cell.getContext()
                      )}
                    </td>
                  );
                })}
              </tr>
            );
          })}
          {table.getRowModel().rows.length === 0 && (
            <tr>
              <td
                colSpan={columns.length}
                className="px-4 py-8 text-center font-mono-num text-xs text-[#57534E]"
              >
                NENHUM ARTISTA ENCONTRADO COM OS FILTROS ATUAIS.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
