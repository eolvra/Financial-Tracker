"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "./ThemeProvider";

export const DASHBOARDS = [
  { slug: "markets", label: "Financial Markets", n: 1 },
  { slug: "currency", label: "Currency & Purchasing Power", n: 2 },
  { slug: "inflation", label: "Inflation & Cost of Living", n: 3 },
  { slug: "housing", label: "Housing Market", n: 4 },
  { slug: "economy", label: "Economy & Recession Monitor", n: 5 },
  { slug: "decisions", label: "Personal Decision Center", n: 6 },
];
const TOOLS = [
  { href: "/watchlists", label: "Watchlists" },
  { href: "/quality", label: "Data quality" },
  { href: "/sources", label: "Data sources" },
];

export default function Nav() {
  const path = usePathname();
  const { theme, toggle } = useTheme();
  const item = (href: string, label: string, prefix?: string) => {
    const active = path === href || (href !== "/" && path.startsWith(href));
    return (
      <Link key={href} href={href}
        className="flex items-center gap-2 px-3 py-1.5 rounded-md text-[13px]"
        style={{ background: active ? "var(--surface-2)" : undefined, color: active ? "var(--text-primary)" : "var(--text-secondary)", fontWeight: active ? 600 : 400 }}>
        {prefix && <span className="faint num w-3 text-[11px]">{prefix}</span>}
        {label}
      </Link>
    );
  };
  return (
    <nav className="w-60 shrink-0 h-screen sticky top-0 flex flex-col gap-1 p-3 border-r" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
      <Link href="/" className="px-3 py-2 mb-2">
        <div className="text-[15px] font-semibold tracking-tight">FIP</div>
        <div className="text-[11px] faint leading-tight">Financial & Economic Intelligence</div>
      </Link>
      {item("/", "Overview")}
      <div className="text-[10px] uppercase tracking-wider faint px-3 mt-3 mb-1">Dashboards</div>
      {DASHBOARDS.map((d) => [
        item(`/${d.slug}`, d.label, String(d.n)),
        d.slug === "housing" ? item("/local", "Local housing (states, metros)", "↳") : null,
      ])}
      <div className="text-[10px] uppercase tracking-wider faint px-3 mt-3 mb-1">Tools</div>
      {TOOLS.map((t) => item(t.href, t.label))}
      <div className="mt-auto px-3 flex items-center justify-between">
        <button className="btn" onClick={toggle} aria-label="Toggle colour theme">{theme === "dark" ? "☀ Light" : "☾ Dark"}</button>
        <a className="text-[11px] link" href="/api/v1/health" target="_blank">API</a>
      </div>
    </nav>
  );
}
