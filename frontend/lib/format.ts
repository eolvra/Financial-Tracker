export function fmtNum(v: number | null | undefined, unitsShort?: string | null, digits?: number): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const a = Math.abs(v);
  const d = digits ?? (a >= 1000 ? 0 : a >= 100 ? 1 : 2);
  const s = v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  if (!unitsShort) return s;
  if (unitsShort === "%") return `${s}%`;
  if (unitsShort === "pp") return `${s} pp`;
  if (unitsShort.startsWith("USD") && unitsShort.length === 3) return `$${s}`;
  return s;
}

export function fmtBig(v: number | null | undefined, unitsShort?: string | null): string {
  if (v === null || v === undefined) return "—";
  // "USD mn"/"USD bn" series are shown in trillions/billions for readability.
  if (unitsShort === "USD mn") {
    if (Math.abs(v) >= 1e6) return `$${(v / 1e6).toFixed(2)} tn`;
    if (Math.abs(v) >= 1e3) return `$${(v / 1e3).toFixed(1)} bn`;
    return `$${v.toFixed(0)} mn`;
  }
  if (unitsShort === "USD bn") {
    if (Math.abs(v) >= 1e3) return `$${(v / 1e3).toFixed(2)} tn`;
    return `$${v.toFixed(1)} bn`;
  }
  if (unitsShort === "claims" || unitsShort === "listings" || unitsShort === "units") return Math.round(v).toLocaleString("en-US");
  return fmtNum(v, unitsShort);
}

export function fmtDate(iso: string | null | undefined, freq?: string): string {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
  if (freq === "m") return d.toLocaleDateString("en-US", { month: "short", year: "numeric" });
  if (freq === "q") return `Q${Math.floor(d.getMonth() / 3) + 1} ${d.getFullYear()}`;
  if (freq === "a") return String(d.getFullYear());
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "never";
  return new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
}

export function fmtChange(v: number | null | undefined, basis: "pct" | "pp" | "abs", unitsShort?: string | null): string {
  if (v === null || v === undefined) return "—";
  const sign = v > 0 ? "+" : v < 0 ? "−" : "±";
  const a = Math.abs(v);
  if (basis === "pct") return `${sign}${a.toFixed(a >= 10 ? 1 : 2)}%`;
  if (basis === "pp") return `${sign}${a.toFixed(2)} pp`;
  return `${sign}${fmtBig(a, unitsShort).replace("$", "$")}`;
}

export function ordinal(n: number): string {
  const r = Math.round(n);
  const s = ["th", "st", "nd", "rd"], v = r % 100;
  return r + (s[(v - 20) % 10] || s[v] || s[0]);
}
