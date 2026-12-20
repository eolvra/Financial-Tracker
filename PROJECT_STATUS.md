# Project Status

_Last updated: 2026-12-20 · Milestone: **Phase 3 (part 1) — housing drill-down by state and metro (verified live)**_

The platform is **not complete**. This milestone is the foundation the six dashboards will
be built out on.

## Completed

**Foundation (Phase 1)**
- Project structure, Docker Compose (db, backend, worker, frontend), `.env` configuration, Windows PowerShell helpers.
- PostgreSQL schema for all six dashboards (sources, geographies, indicators, bitemporal observations, refresh runs/logs, data-quality issues, watchlists) with an Alembic migration.
- FastAPI application with ~30 endpoints and OpenAPI docs.
- Next.js/TypeScript/Tailwind frontend: navigation for all six dashboards, overview page, indicator drill-down, data-quality page, watchlists, data-sources page; dark and light themes.

**Data infrastructure (part of Phase 2)**
- YAML indicator catalog: 141 entries across the six dashboards — 128 FRED series plus 13 explicitly unavailable items with reasons.
- FRED connector: metadata, paginated observations, original publisher/release, rate limiting, retries, ALFRED vintage history (with chunking fallback).
- Ingestion with revision preservation (old values never overwritten), retained history when FRED narrows a licensed window, per-indicator commits.
- Validation on every run: duplicates, source-missing values, gaps in monthly/quarterly/annual series, robust outlier flags on recent changes, non-positive values in level series, metadata mismatches, source errors.
- Quality statuses (current, delayed, stale, under revision, estimated, unavailable, not loaded).
- Scheduler (worker): twice-daily refresh, weekly ALFRED sync, hourly status re-evaluation, initial load on first start.

**Analytics (part of Phase 4)**
- Date-matched transforms (YoY %, YoY change, period %, annualized, rebased, cumulative); rates change in percentage points.
- Summary statistics: latest vs mean/median/min/max, percentiles over full/10/20/30-year windows, z-score, 3-month trend rule, plain-English historical context.
- Cycle comparison against NBER recessions (1969–2020) and labelled market episodes (2000–02, 2007–09, 2020, 2022).
- Recession monitor: yield curve (10Y–3M, 10Y–2Y), real-time Sahm rule, unemployment vs 12-month low, claims vs 52-week low (labelled heuristic), Chauvet-Piger probability, NBER flag; explains indicator vs probability vs confirmed recession vs slowdown.
- Correlation endpoint with causation caveat.

**Dashboards**
- Dashboard 1 (Markets): equities, VIX, full Treasury curve widget (today vs 1y/2y ago), curve spreads, real yields and breakevens, credit spreads, policy rate and Fed balance sheet, commodities, dollar, financial conditions, federal debt.
- Dashboards 2–6 render all their FRED-available indicators with live data, plus: FX comparison (rebased, up to 8 countries, change table), CPI category cumulative increases (5/10/20/30y), headline vs core inflation, wages vs prices, purchasing-power calculator, recession panel, mortgage calculator.

**Key call-outs** (added 2026-12-19, on request)
- A "Key call-outs" box at the top of every dashboard, a smaller box in each section, and a cross-dashboard box on the Overview.
- Rule-based only (`backend/app/analytics/callouts.py`): readings beyond the 95th/5th percentile of 20 years, highest/lowest in 5+ years, 3-month moves ≥2.5× typical, rates/spreads changing sign, stale or failed data. At most 2 per category in the ranked lists so one area cannot crowd out the rest. Each links to the indicator.
- Trending series (price indexes, dollar amounts, payrolls, GDP levels …) are now ranked by their **12-month change** rather than their level, which was always near the 99th percentile and therefore misleading. Configurable per indicator with `percentile_basis` in the catalog.

**Phase 2 connectors** (built and verified live on the owner's PC, 2026-12-19)
- BLS (batched, incremental), Treasury Fiscal Data, BEA (NIPA, line-description guard), Census EITS, FHFA HPI master file. Shared HTTP helper with retries and key redaction.
- 33 new catalog indicators (173 in total): CPI motor vehicle insurance (moved from FRED, which does not carry it) and 9 detailed CPI items, U-6, production-worker earnings, Employment Cost Index; Treasury debt to the penny, average rate on marketable debt, 10-year auction yield and bid-to-cover (replacing the "Treasury auctions" placeholder); BEA real GDP growth and contributions to growth; Census units under construction and single-family starts; FHFA purchase-only HPI for the U.S. and the nine Census divisions.
- New dashboard sections: Detailed CPI items, What is driving growth, Home prices by region.
- `python -m app.cli verify-sources` fetches every non-FRED indicator without storing and reports each one.
- Migration 0002 widens the series-ID column for the longer specs.

**Phase 3 part 1: housing drill-down by location** (built and verified live on the owner's PC, 2026-12-20: 1,798 place series loaded, 0 failed — FHFA 51 states and 410 metro areas/divisions; ACS 51 states and 393 metro areas for each measure)
- New "Local housing" page (`/local`): pick a state or metro area, compare up to 4 places side by side against the U.S., rankings by 1-year change.
- FHFA HPI by state (purchase-only, quarterly, seasonally adjusted) and by metro area (all-transactions, quarterly, not seasonally adjusted), discovered from the master file.
- New Census ACS 1-year connector: median home value, median gross rent, median household income for the U.S., every state and every metro area (2005 onward; 2020 has no standard 1-year release and is left as a gap, not filled).
- Derived price-to-income and rent-to-income ratios, labelled as derived (computed by the platform from two official series).
- Local series are stored as "panels" (one indicator per place) and refreshed by a separate daily job (`refresh-local`), so a slow download cannot delay the national refresh. Migration 0003.
- Data-quality page has a National / States & metros toggle.
- Added 2026-12-20 after the first live check: FHFA publishes the 11 largest metros (Atlanta, New York, Dallas …) only by metropolitan division, which split them into two unlinked list entries. Census ACS metropolitan divisions are now loaded and linked to their metro, divisions are listed under their metro, and a metro without its own index points to its divisions. A "How to read the home price chart" section explains the rebased y-axis with an example from the current selection. On the live API, recent ACS years refuse a wildcard metro for divisions, so divisions are fetched metro by metro (verified with a manual query, 2026-12-20); each FHFA division is linked to its metro using the 2023 OMB delineations; places a source no longer publishes are hidden, with their history kept. Awaiting a final live refresh.
- "How to read this chart" guides (added 2026-12-20, on request): a collapsible guide under every chart (indicator history, yield curve, curve spreads, CPI categories, headline vs core, FX, policy rate, Fed balance sheet, wages vs prices, Sahm rule, local home prices) and one for the indicator cards on every dashboard. The time-series guide changes with the selected view (level, YoY %, rebased …).

**Phase 3 part 2: international purchasing power** (built and verified live on the owner's PC, 2026-12-20: 1,023 country series, 0 failed; about 200 economies per indicator)
- New World Bank Indicators connector (no key): GDP per person at PPP, PPP conversion factors for GDP and for household consumption, official exchange rate and CPI inflation for every economy (regional and income-group aggregates excluded), annual, loaded as panels by `refresh-local`.
- Currency dashboard, "Purchasing power across countries": chart comparing up to 8 countries with the U.S. as a dotted reference line, and a sortable, searchable table of every country (alphabetical by default; no country featured). Derived and labelled: whole-economy price level and consumer cost of living vs the U.S. (PPP factor for private consumption / exchange rate, same year) and "what $100 buys". Comparability notes and how-to-read guides for each view.
- The "GDP per capita, PPP" placeholder card is replaced by this comparison; the remaining placeholder now covers OECD wages and housing affordability only. Catalog entries removed from the catalog now leave all dashboards on sync (history kept).

**Phase 5: Personal Decision Center tools** (built 2026-12-20; tested and smoke-tested with synthetic scratch data; **live check pending on the owner's PC**)
- Kept: mortgage payment/amortization calculator and purchasing-power calculator.
- New: rent vs buy (net worth of each choice year by year, break-even year), fixed vs adjustable rate (four labelled index scenarios incl. worst case at every cap, payment paths, cost vs fixed counting balance still owed), refinance break-even (quick rule and true break-even counting balance owed, optional rolled-in costs), emergency fund (target, gap, months to reach it, median unemployment duration for context), savings vs inflation (balance in today's dollars, real return).
- Market inputs are pre-filled from the latest loaded data with source and date (`/api/v1/calculators/defaults`): 30/15-year mortgage averages, 30-day SOFR, 10-year Treasury, 10-year breakeven inflation, FDIC national savings rate, CPI last 12 months, and 10-year average rent (CPI) and home-price (Case-Shiller) growth, labelled as past, not a forecast. A value not loaded is left blank, never invented. Personal inputs start as example numbers labelled "Your number". Every result says it is hypothetical and not advice; income-tax effects are not modelled.
- New FRED series: SOFR30DAYAVG (30-day average SOFR), UEMPMED (median weeks unemployed), SNDR (FDIC national savings rate). **Not yet verified live.**
- No free source publishes a current ARM rate (Freddie Mac ended its 5/1 ARM survey in 2022), so the ARM starting rate is entered by the user.

**Tests**: 78 backend tests (incl. Phase 5 decision-tool math and endpoints) (incl. local housing connectors, panels pipeline and location API) (incl. Phase 2 connectors against recorded-shape responses) (incl. call-out rules) (catalog consistency, FRED parsing/pagination/errors/retries/vintage merge/publisher, ingestion/revisions/as-of queries/retention/failure isolation/outliers, transforms, statistics, finance math, status rules, recession signals, cycle alignment, API endpoints incl. CSV and watchlists). Frontend type-checks and builds.

## Verification status — read this

| Item | Status |
|---|---|
| Backend unit + API tests | **Pass** (78/78) on PostgreSQL 16 |
| **FHFA (live)** | **Working** on the owner's PC (2026-12-19): all 10 HPI series, 1991 to Sep 2026. |
| **Treasury Fiscal Data (live)** | **Working** (2026-12-19): debt to the penny, average interest rate, 10-year auction yield and bid-to-cover. |
| **BEA (live)** | **Working** (2026-12-19): real GDP growth and the four contributions, 1947 to Q3 2026. |
| **Census (live)** | **Working** (2026-12-19) for units under construction. Single-family starts did not match the Census code tried, so that indicator now comes from FRED (HOUST1F). |
| **BLS (live)** | **Working** (2026-12-19): all 13 series, e.g. motor vehicle insurance CPI 1985 to Nov 2026, U-6, ECI. |
| Frontend type check and production build | **Pass** |
| UI rendering | Smoke-tested in headless Chrome against a throwaway database filled with synthetic values (never part of the app) |
| **FRED integration against the live API** | **Working** on the owner's Windows PC (2026-12-19): live values loaded (e.g. CPI Nov 2026, effective fed funds, mortgage rates). First live refresh: 127 of 128 FRED series loaded; the one rejection (CPI motor vehicle insurance, CUSR0000SETE, "series does not exist") is now marked unavailable and moves to the BLS connector in Phase 2. |
| `docker compose up` | **Working** on Windows (Docker Desktop, WSL 2): all four containers built and started. |

## In progress / next milestone
1. Live check of Phase 5 decision tools on the owner's PC.
2. Rest of Phase 3: OECD wages and housing affordability; county-level housing.
3. Code is on GitHub (eolvra/Financial-Tracker); updates are `git pull` + `docker compose up -d --build`.

## Outstanding tasks (by phase)
- **Phase 2 (remaining):** gold via IMF; FOMC announcements timeline.
- **Phase 3:** County-level housing (state and metro are built); OECD wages and house-price-to-income by country (World Bank PPP, price levels and inflation are built); household debt from NY Fed; watchlist price source (needs your decision on a market-data provider).
- **Phase 4:** Scenario engine (rates +1%, home prices −10%, etc.), cross-indicator relationship views in the UI, inflation-adjusted series toggle (real home prices, real wages), monthly/annual aggregation toggle.
- **Phase 5:** Live check of the new tools and their three FRED series; tax effects in rent vs buy (not modelled); scenario analysis depends on Phase 4.
- **Phase 6:** Performance (materialized summaries), export (Excel/PDF), frontend tests, authentication and HTTPS for remote access, cloud deployment guide.

## Known issues / limitations
- Fixed 2026-12-19: request logs printed the FRED API key (httpx logs full URLs). httpx request logging is now off, and every log line and stored error is redacted (`api_key=***`).
- Call-outs and outlier checks (fixed 2026-12-19): "sharp move" and outlier checks now measure prices, indexes, FX and dollar amounts in percent, against the last 10 years, so series that grew many times over (oil since 1987, trade balance since 1992, PPI since 1913) no longer look outsized. Rates and spreads still use percentage points.
- ICE BofA spreads (e.g. high-yield OAS) carry only about 3 years of history on FRED, so their percentiles say "since records began in 2023".
- S&P 500 and Dow history on FRED is ~10 years; ICE BofA corporate series may be restricted; existing home sales ~13 months.
- No market-data source: Russell 2000, breadth, sectors, valuation and individual stock/ETF prices are unavailable (shown as such).
- Local housing covers states and metro areas only (no counties or ZIP codes yet). FHFA indexes cover only homes with Fannie Mae/Freddie Mac mortgages; ACS 1-year data covers areas of 65,000+ people and is published about 9 months after the survey year.
- Recession claims rule (10%/20% above 52-week low) is a platform heuristic and is labelled as one.
- Freshness thresholds are frequency-based; series with unusual release schedules (e.g. annual income) may need per-indicator tuning.
- Dashboard API recomputes summaries on request (cached per indicator until the next update); fine for one user, to be optimised in Phase 6.
