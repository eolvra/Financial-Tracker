"use client";
import { useState } from "react";
import { apiSend, useApi } from "@/lib/api";
import { ErrorBox, PageHeader, Panel } from "@/components/Common";
import IndicatorCard from "@/components/IndicatorCard";
import type { Card, IndicatorMeta } from "@/lib/types";

interface WL { id: number; name: string; description: string | null; items: { id: number; asset_type: string; symbol: string; label: string | null; indicator_key: string | null; data?: Card | null; data_note?: string }[] }

export default function Watchlists() {
  const { data: lists, reload } = useApi<WL[]>("/watchlists");
  const { data: catalog } = useApi<IndicatorMeta[]>("/indicators?available=true");
  const [active, setActive] = useState<number | null>(null);
  const [tick, setTick] = useState(0);
  const { data: wl, error } = useApi<WL>(active ? `/watchlists/${active}?t=${tick}` : null);
  const [name, setName] = useState("");
  const [item, setItem] = useState({ asset_type: "indicator", symbol: "", indicator_key: "" });
  const [err, setErr] = useState<string | null>(null);

  const create = async () => {
    if (!name.trim()) return;
    const w = await apiSend<WL>("/watchlists", "POST", { name });
    setName(""); reload(); if (w) setActive(w.id);
  };
  const add = async () => {
    if (!active) return;
    setErr(null);
    const body = item.asset_type === "indicator" || item.indicator_key
      ? { asset_type: item.asset_type, symbol: item.symbol || item.indicator_key, indicator_key: item.indicator_key || null }
      : { asset_type: item.asset_type, symbol: item.symbol };
    try { await apiSend(`/watchlists/${active}/items`, "POST", body); setItem({ ...item, symbol: "", indicator_key: "" }); setTick((t) => t + 1); }
    catch (e: any) { setErr(e.message); }
  };
  const remove = async (id: number) => { await apiSend(`/watchlists/${active}/items/${id}`, "DELETE"); setTick((t) => t + 1); };
  const delList = async () => { if (active) { await apiSend(`/watchlists/${active}`, "DELETE"); setActive(null); reload(); } };

  return (
    <div className="flex flex-col gap-4">
      <PageHeader title="Watchlists" subtitle="Track indices, rates, commodities, currencies and any catalog indicator. Individual stocks and ETFs can be saved now; their prices will appear once a market-data source is integrated (see DATA_SOURCES.md)." />
      <div className="flex flex-wrap gap-2 items-center">
        {(lists ?? []).map((l) => <button key={l.id} className="btn" aria-pressed={active === l.id} onClick={() => setActive(l.id)}>{l.name} ({l.items.length})</button>)}
        <input className="input" placeholder="New watchlist name" value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && create()} />
        <button className="btn" onClick={create}>Create</button>
      </div>
      {error && <ErrorBox error={error} />}
      {wl && (
        <Panel title={wl.name} right={<button className="btn" onClick={delList}>Delete list</button>}>
          <div className="flex flex-wrap gap-2 items-end text-[12px] mb-3">
            <label className="flex flex-col gap-1">Type
              <select className="input" value={item.asset_type} onChange={(e) => setItem({ ...item, asset_type: e.target.value })}>
                {["indicator", "index", "rate", "commodity", "fx", "stock", "etf"].map((t) => <option key={t}>{t}</option>)}
              </select>
            </label>
            {["stock", "etf"].includes(item.asset_type) ? (
              <label className="flex flex-col gap-1">Ticker<input className="input w-28" value={item.symbol} onChange={(e) => setItem({ ...item, symbol: e.target.value })} /></label>
            ) : (
              <label className="flex flex-col gap-1">Catalog series
                <select className="input max-w-sm" value={item.indicator_key} onChange={(e) => setItem({ ...item, indicator_key: e.target.value })}>
                  <option value="">Choose…</option>
                  {(catalog ?? []).map((c) => <option key={c.key} value={c.key}>{c.name}</option>)}
                </select>
              </label>
            )}
            <button className="btn" style={{ padding: "5px 14px" }} onClick={add}>Add</button>
            {err && <span style={{ color: "var(--critical-text)" }}>{err}</span>}
          </div>
          <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))" }}>
            {wl.items.map((it) => (
              <div key={it.id} className="relative">
                {it.data ? <IndicatorCard card={it.data} /> : (
                  <div className="card p-3 text-[12px] h-full"><div className="text-[13px] font-medium">{it.symbol} <span className="faint">({it.asset_type})</span></div><div className="muted mt-1">{it.data_note}</div></div>
                )}
                <button className="absolute bottom-2 right-2 text-[11px] faint hover:underline" onClick={() => remove(it.id)}>remove</button>
              </div>
            ))}
            {wl.items.length === 0 && <div className="muted text-sm">Empty. Add a series above.</div>}
          </div>
        </Panel>
      )}
    </div>
  );
}
