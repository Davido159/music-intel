"use client";

import { useEffect, useState } from "react";
import { Command } from "cmdk";
import { Search } from "lucide-react";
import type { ArtistSummary } from "@/lib/api";

interface CommandMenuProps {
  artists: ArtistSummary[];
  onFilterCountry: (c: string | null) => void;
  onFilterTier: (t: number | null) => void;
  onSelectArtist: (name: string) => void;
  onSwitchTab: (tab: "radar" | "market" | "economy" | "scout") => void;
}

export function CommandMenu({
  artists,
  onFilterCountry,
  onFilterTier,
  onSelectArtist,
  onSwitchTab,
}: CommandMenuProps) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex items-center gap-2 border border-[#121212] bg-[#FAF8F4] px-3 py-1.5 text-xs font-mono-num hover:bg-[#ECE7DC]"
      >
        <Search className="w-3.5 h-3.5" />
        <span>Comando rápido</span>
        <kbd className="border border-[#C9C2B2] px-1 text-[10px] text-[#57534E]">
          Ctrl+K
        </kbd>
      </button>
    );
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-black/40 flex items-start justify-center pt-24 px-4"
      onClick={() => setOpen(false)}
    >
      <div
        className="w-full max-w-lg border-2 border-[#121212] bg-[#F4F1EA] shadow-none"
        onClick={(e) => e.stopPropagation()}
      >
        <Command label="Comando editorial">
          <div className="flex items-center border-b border-[#C9C2B2] px-3">
            <Search className="w-4 h-4 text-[#57534E] mr-2" />
            <Command.Input
              autoFocus
              placeholder="Buscar artista, filtrar país (KR/JP/TH) ou trocar visão..."
              className="w-full py-3 bg-transparent text-sm outline-none font-mono-num placeholder:text-[#57534E]"
            />
          </div>
          <Command.List className="max-h-80 overflow-y-auto p-2 text-sm">
            <Command.Empty className="py-6 text-center text-xs font-mono-num text-[#57534E]">
              Sem correspondências.
            </Command.Empty>

            <Command.Group
              heading="Filtros de Mercado & Nível"
              className="text-[10px] uppercase tracking-widest text-[#57534E] px-2 py-1"
            >
              {[
                { label: "Todos os Mercados (KR + JP + TH)", action: () => { onFilterCountry(null); onSwitchTab("radar"); } },
                { label: "Filtrar: Coreia do Sul (KR)", action: () => { onFilterCountry("KR"); onSwitchTab("radar"); } },
                { label: "Filtrar: Japão (JP)", action: () => { onFilterCountry("JP"); onSwitchTab("radar"); } },
                { label: "Filtrar: Tailândia (TH)", action: () => { onFilterCountry("TH"); onSwitchTab("radar"); } },
                { label: "Filtrar: Apenas Nível 1 (Radar Emergente)", action: () => { onFilterTier(1); onSwitchTab("radar"); } },
                { label: "Filtrar: Nível 3 (Expansão Regional)", action: () => { onFilterTier(3); onSwitchTab("radar"); } },
                { label: "Abrir Mercado: Músicas & Gêneros", action: () => onSwitchTab("market") },
                { label: "Abrir Comparador Geoeconômico", action: () => onSwitchTab("economy") },
                { label: "Abrir Mesa do Scout (Watchlist)", action: () => onSwitchTab("scout") },
              ].map((cmd) => (
                <Command.Item
                  key={cmd.label}
                  onSelect={() => {
                    cmd.action();
                    setOpen(false);
                  }}
                  className="px-2 py-1.5 cursor-pointer aria-selected:bg-[#121212] aria-selected:text-[#F4F1EA] font-sans-ui"
                >
                  {cmd.label}
                </Command.Item>
              ))}
            </Command.Group>

            <Command.Group
              heading="Artistas no Radar"
              className="text-[10px] uppercase tracking-widest text-[#57534E] px-2 py-1 mt-2"
            >
              {artists.slice(0, 40).map((a) => (
                <Command.Item
                  key={a.artist_name}
                  value={a.artist_name}
                  onSelect={() => {
                    onSelectArtist(a.artist_name);
                    onSwitchTab("radar");
                    setOpen(false);
                  }}
                  className="flex items-center justify-between px-2 py-1.5 cursor-pointer aria-selected:bg-[#121212] aria-selected:text-[#F4F1EA]"
                >
                  <span>{a.artist_name}</span>
                  <span className="font-mono-num text-[11px] opacity-75">
                    N{a.tier_level} · {a.countries_active.join("/")}
                  </span>
                </Command.Item>
              ))}
            </Command.Group>
          </Command.List>
        </Command>
      </div>
    </div>
  );
}
