# FIP — Financial & Economic Intelligence Platform

A personal, self-hosted web application for understanding U.S. financial markets, the
economy, inflation, housing, currencies and purchasing power — with source-tracked
historical data that accumulates over time.

* **Six dashboards:** Financial Markets · Currency & Global Purchasing Power · Inflation &
  Cost of Living · U.S. Housing · Economic Health & Recession Monitor · Personal Financial
  Decision Center — plus an overview page, indicator drill-downs, watchlists, a data-quality
  page and a data-sources page.
* **Real data only.** Every value comes from an official/free source (FRED/ALFRED today) with
  publisher, series id, units, frequency, seasonal adjustment, retrieval time and quality
  status. Missing data is shown as missing. Unavailable indicators say why.
* **History is kept.** Revisions never overwrite old values (bitemporal storage), and ALFRED
  vintages let you see what was known on a past date.

> Status: **Phase 1 milestone** (foundation + first working dashboards). Not complete — see
> [PROJECT_STATUS.md](PROJECT_STATUS.md).

---

## 1. What you need (Windows)

| Software | Why | Get it |
|---|---|---|
| **Docker Desktop** (with WSL 2) | Runs the database, API, scheduler and web app with one command | https://www.docker.com/products/docker-desktop/ |
| **Git** | Version control | https://git-scm.com/download/win |
| **FRED API key** (free) | Downloads the data | https://fred.stlouisfed.org/docs/api/api_key.html (free account, key is issued instantly) |

Optional, only for running without Docker: Python 3.12+, Node.js 20+, PostgreSQL 16.

## 2. Configure

```powershell
cd fip
Copy-Item .env.example .env
notepad .env        # paste your key after FRED_API_KEY=
```

Optional free keys add more data (all go in `.env`):

| Key | Unlocks | Get it |
|---|---|---|
| `BLS_API_KEY` | Detailed CPI items, ECI, U-6 (works without a key, but only 25 requests/day) | https://data.bls.gov/registrationEngine/ |
| `BEA_API_KEY` | GDP growth drivers | https://apps.bea.gov/api/signup/ |
| `CENSUS_API_KEY` | Construction pipeline | https://api.census.gov/data/key_signup.html |

Treasury and FHFA data need no key. Without a key, those indicators show the missing-key
message on the Data quality page; nothing else is affected.

API keys live only in `.env`, which is git-ignored. Never commit it.

## 3. Run the application

```powershell
docker compose up -d --build
```

Then open **http://localhost:3000**. API documentation (interactive) is at
http://localhost:8000/docs.

On first start the `worker` container creates the database tables, loads the indicator
catalog and downloads full history for every available indicator (about 130 FRED series;
expect roughly 5–10 minutes because FRED allows ~120 requests per minute), followed by the
ALFRED vintage history for the vintage-tracked series. Watch progress with:

```powershell
docker compose logs -f worker
```

After that, data refreshes automatically at 07:00 and 17:00 (America/New_York), vintages
weekly on Sunday, and statuses (current → delayed → stale) are re-evaluated hourly.

Stop with `docker compose down` (data is kept in the `pgdata` volume). `docker compose down -v`
deletes the database.

### Useful commands

```powershell
docker compose exec backend python -m app.cli refresh                 # refresh everything now
docker compose exec backend python -m app.cli refresh --keys cpi,ust_10y
docker compose exec backend python -m app.cli refresh --vintages      # ALFRED vintage history
docker compose exec backend python -m app.cli status                  # quality status table
docker compose exec backend python -m app.cli verify-sources          # test BLS/Treasury/BEA/Census/FHFA without storing
docker compose exec backend python -m app.cli refresh-local           # load state/metro housing data (Local housing page)
.\scripts\refresh.ps1 -Vintages                                       # same as above, PowerShell helper
```

### Running without Docker (development)

1. Install PostgreSQL 16, create user `fip` / password `fip` and databases `fip` and `fip_test`.
2. Backend: `.\scripts\dev-backend.ps1` (creates a venv, installs, migrates, starts the API on :8000).
3. Load data: `cd backend; .\.venv\Scripts\Activate.ps1; python -m app.cli refresh`
4. Scheduler (optional): `python -m app.worker`
5. Frontend: `.\scripts\dev-frontend.ps1` (http://localhost:3000)

### Tests

```powershell
cd backend
python -m pytest -q        # uses TEST_DATABASE_URL, default postgresql+psycopg://fip:fip@localhost:5432/fip_test
cd ..\frontend
npm run lint               # TypeScript type check
```

Inside Docker:

```powershell
docker compose exec db createdb -U fip fip_test          # once
docker compose exec -e TEST_DATABASE_URL=postgresql+psycopg://fip:fip@db:5432/fip_test backend python -m pytest -q
```

Tests use small FRED-shaped fixtures; they never touch the real database.

## 4. Environment configuration

| Variable | Default | Purpose |
|---|---|---|
| `FRED_API_KEY` | — | **Required** for data downloads |
| `BLS_API_KEY`, `BEA_API_KEY`, `CENSUS_API_KEY` | — | For upcoming connectors (all free) |
| `DATABASE_URL` | `postgresql+psycopg://fip:fip@localhost:5432/fip` | Used outside Docker |
| `POSTGRES_USER/PASSWORD/DB` | fip/fip/fip | Docker database |
| `SCHEDULER_TIMEZONE` | America/New_York | Scheduler time zone |
| `REFRESH_HOURS` | 7,17 | Hours for the daily refresh |
| `VINTAGE_SYNC_DAY` | sun | Day for the weekly ALFRED sync |
| `ADMIN_TOKEN` | — | Enables `POST /api/v1/admin/refresh` (header `X-Admin-Token`) |
| `LOG_LEVEL` | INFO | Logging |

## 5. How to add data

**A new FRED series** (most common):

1. Add an entry to `backend/app/catalog/indicators.yaml` (key, name, `source: fred`,
   `series_id`, category, frequency, units, plus description/why/limitations).
2. Add the key to a section in `backend/app/catalog/dashboards.yaml`.
3. `python -m app.cli refresh --keys <key>` (it loads catalog changes first; keys may be separated by commas or spaces).
4. `python -m app.cli gen-docs` to regenerate DATA_DICTIONARY.md.

No code changes are needed; the dashboard, drill-down, analytics and quality checks pick it up.

**A new source** (e.g. BLS, Treasury, World Bank): implement a connector in
`backend/app/connectors/` with `fetch(series_id, vintages=False, with_publisher=False) ->
FetchResult`, register it in `connectors/__init__.py`, add tests with recorded fixtures,
verify it against the live API, then set its `integration_status: integrated` in
`sources.yaml`. Storage, revision tracking, validation and the UI are shared.

## 6. Using the dashboards

* **Overview** — headline readings across all areas; the banner tells you if setup is missing.
* **Cards** show latest value, short-term and 1-year change (percentage points for rates),
  the percentile versus the last 20 years, a 5-year sparkline, frequency, publisher and a
  status badge. Click a card for the full page.
* **Indicator page** — interactive history (1Y…Max, zoom, hover), transforms (YoY %, change,
  rebased), NBER recession shading, CSV download, "as published on" date for vintage-tracked
  series, historical statistics, plain-English historical context, cycle comparison with
  2001, 2007–09, 2020 and other periods, full source/audit metadata and quality findings.
* **Markets** — yield curve today vs 1 and 2 years ago, curve spreads, policy rate and Fed
  balance sheet, credit spreads, real yields, commodities, dollar, financial conditions.
* **Currency** — dollar vs up to 8 selected currencies (rebased), change table, real
  effective exchange rate. Countries are treated identically.
* **Inflation** — headline/core CPI and PCE, cumulative increases by category over
  5/10/20/30 years, wages vs prices, purchasing-power calculator.
* **Housing** — prices, construction, sales, commercial listing data (labelled), mortgage
  rates and delinquency. State/metro drill-down is not built yet.
* **Economy** — recession monitor with explicit rules, growth, labor, business, household debt.
* **Decisions** — key conditions plus a mortgage calculator (more tools in Phase 5).
* **Data quality** — every indicator's status, every refresh run, every warning.

Nothing in the app is a forecast or investment advice. Scenario and calculator outputs are
labelled hypothetical.
