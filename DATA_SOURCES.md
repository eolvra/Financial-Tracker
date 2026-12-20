# Data Sources

All sources used or planned are **free**. No paid service is used, and none will be added
without your approval. Per-series identifiers are in [DATA_DICTIONARY.md](DATA_DICTIONARY.md)
(generated from the catalog). A source is "integrated" only after its connector has been
verified against the live API.

## Integrated

### FRED / ALFRED — Federal Reserve Bank of St. Louis
* API docs: https://fred.stlouisfed.org/docs/api/fred/ · key: https://fred.stlouisfed.org/docs/api/api_key.html
* Access: free API key (`FRED_API_KEY`). Limit ~120 requests/minute; the connector paces
  requests at ~0.55 s and retries 429/5xx with backoff.
* Endpoints used: `series` (metadata), `series/observations` (values, paginated by 100,000),
  `series/release` + `release/sources` (original publisher), and `series/observations` with
  `realtime_start=1776-07-04&realtime_end=9999-12-31` for ALFRED vintages.
* Why FRED first: one free, stable API that redistributes the official series from BLS,
  BEA, Census, the Federal Reserve Board, Treasury (H.15 yields), Freddie Mac, FHFA, the
  Department of Labor, EIA, BIS and others, with consistent metadata and vintage history.
  The original publisher is recorded for every series and shown in the app.
* Known limitations:
  * **Licensed series have limited history on FRED:** S&P 500 and Dow Jones (~10 years of
    daily data), ICE BofA corporate bond indices (history may be restricted), NAR existing
    home sales (~13 months). The platform keeps every observation it has ever downloaded, so
    its own history grows beyond the window FRED serves.
  * Some series are withdrawn by their owners (e.g. ISM PMI in 2016, LBMA gold in 2022).
    Withdrawn series fail ingest visibly and show as Unavailable.
  * Realtor.com listing series are **commercial** data and are labelled as such.
  * Catalog series IDs must be verified against the live API (first refresh). Any ID that
    FRED rejects is reported on the Data quality page with FRED's error message.

## Phase 2 direct connectors (Treasury, BEA, Census, FHFA verified live 2026-12-19; BLS pending a valid key)

These connectors are written and unit-tested against the documented response formats, but
have **not yet been verified against the live APIs** (the development container cannot reach
them). They stay "planned" in the app's source list until `python -m app.cli verify-sources`
succeeds on a machine that can.

### BLS Public Data API v2 — U.S. Bureau of Labor Statistics
* Docs: https://www.bls.gov/developers/ · key: https://data.bls.gov/registrationEngine/ (`BLS_API_KEY`, free).
* With a key: 50 series and 20 years per query, 500 queries/day. Without: 25 series, 10 years, 25 queries/day.
* The connector batches all BLS indicators of a refresh into as few queries as possible (first
  load: 20-year chunks back to 1940; later refreshes: the last 20 years, which covers CPI's
  five-year seasonal-factor revisions each February). Annual averages (M13) are skipped;
  "-" values are kept as gaps; the preliminary footnote is recorded.
* No vintage archive: revisions are tracked by the platform from the first load.
* Indicators: CPI motor vehicle insurance (not on FRED), rent, owners' equivalent rent, food at
  home/away, electricity, gasoline, new and used vehicles, services less energy, U-6,
  production/nonsupervisory earnings, Employment Cost Index.

### Treasury Fiscal Data API — Bureau of the Fiscal Service
* Docs: https://fiscaldata.treasury.gov/api-documentation/ · no key.
* Endpoints: `debt_to_penny` (daily total public debt), `avg_interest_rates` (average rate on
  marketable debt), `auctions_query` (10-year note new-issue auctions: high yield, bid-to-cover).
* "null" values are kept as gaps. Several values in one period are never averaged silently:
  each spec states how to combine them, and the auction series refuse to load if a quarter
  has more than one new-issue auction.

### BEA API — U.S. Bureau of Economic Analysis
* Docs/key: https://apps.bea.gov/api/signup/ (`BEA_API_KEY`, free, required).
* NIPA table 1.1.1 (real GDP growth, direct) and 1.1.2 (contributions to growth: consumer
  spending, investment, government, net exports). One request per table per refresh.
* Every series states the expected line description; if BEA renumbers a table the load fails
  with a clear message instead of loading the wrong line.

### Census Economic Indicators (EITS) API — U.S. Census Bureau
* Docs: https://api.census.gov/data/timeseries/eits.html · key: https://api.census.gov/data/key_signup.html
  (`CENSUS_API_KEY`, free, **required for every request**).
* New Residential Construction (`resconst`): units under construction (verified live). Single-family starts come from FRED (HOUST1F) because the Census code tried returned no rows.
* Sampling-error rows (`error_data=yes`) are excluded; a spec that matches more than one row per
  month is rejected.

### FHFA House Price Index — Federal Housing Finance Agency
* Docs: https://www.fhfa.gov/data/hpi/datasets · no key.
* Reads the HPI master CSV (https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv) once per
  refresh. Purchase-only, seasonally adjusted, monthly: United States and the nine Census
  divisions. State and metro series are in the same file and will feed the housing drill-down
  (Phase 3).
* Covers only homes bought with Fannie Mae/Freddie Mac mortgages; labelled on every series.

## Planned free sources (connectors not built yet)

| Source | Access | Will provide | Docs |
|---|---|---|---|
| BLS (more series) | Free key | Regional CPI, CES/LAUS state & metro employment (connector built; series to add in Phase 3) | https://www.bls.gov/developers/ |
| BEA (Regional) | Free key | GDP by state, personal income by state/county, regional price parities (cost of living) | https://apps.bea.gov/api/signup/ |
| Census ACS | Free key | ACS housing costs and income by state/metro/county | https://www.census.gov/data/developers.html |
| FHFA HPI (local) | Download, no key | State, metro (CBSA), county and ZIP house price indexes (connector built) | https://www.fhfa.gov/data/hpi |
| HUD User | Free token | Fair Market Rents, income limits | https://www.huduser.gov/portal/dataset/fmr-api.html |
| SEC EDGAR | No key (User-Agent required) | Company financials (XBRL "frames") as a base for valuation/earnings work | https://www.sec.gov/search-filings/edgar-application-programming-interfaces |
| World Bank Indicators | No key | PPP conversion factors, GDP per capita PPP, CPI by country | https://datahelpdesk.worldbank.org/knowledgebase/articles/889392 |
| IMF data | No key | International Financial Statistics, commodity prices (incl. gold, monthly) | https://data.imf.org/ |
| OECD Data Explorer | No key | Comparable wages, CPI, house prices, PPP for OECD members | https://data-explorer.oecd.org/ |
| BIS | No key | Real/nominal effective exchange rates, property prices by country | https://data.bis.org/ |
| Federal Reserve FOMC calendar/press releases | Public pages/RSS | Policy announcements timeline | https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm |

## Gaps that may need a paid source

Nothing below has been purchased. If you want any of it, these are the options to evaluate.
Prices change often and were **not verified** for this document; check the vendor's pricing
page before deciding.

| Missing data | Why free sources are inadequate | Possible sources | Added value |
|---|---|---|---|
| Russell 2000, sector indices, market breadth (advance/decline, new highs/lows), concentration, individual stock & ETF prices for watchlists | Exchange/index-provider data is licensed; FRED only carries a few indices with short history; SEC EDGAR has fundamentals but no prices | Market-data APIs with free/low-cost tiers (e.g. Tiingo, Alpha Vantage, Polygon/Massive, EODHD, Nasdaq Data Link) — terms of use differ, some forbid storage | Daily prices for any ticker → watchlists, breadth, sector performance, long S&P history |
| S&P 500 P/E, forward P/E, earnings, dividend yield | Index-level fundamentals are S&P DJI products; forward estimates come from analyst consensus (commercial only) | S&P DJI data subscriptions, FactSet/LSEG (institutional). Free partial alternative: Robert Shiller's online dataset (CAPE, trailing earnings, dividends; monthly, not an official source) | Proper valuation context |
| ISM PMIs, Conference Board LEI & Consumer Confidence | Licensed by ISM / The Conference Board | Direct subscriptions | The well-known headline numbers; free proxies (regional Fed surveys, OECD composite, U. Michigan) are used instead |
| Pending home sales, existing-home median price history, mortgage applications, foreclosures/REO, negative equity, sale-to-list, % price reductions by metro | NAR, MBA, ATTOM, CoreLogic data are commercial | NAR/MBA subscriptions, ATTOM, CoreLogic; free partial: Redfin Data Center & Zillow Research downloads (commercial but freely downloadable, check terms), NY Fed Household Debt & Credit report | Full housing-cycle picture at metro level |
| Gold price (daily, LBMA) | LBMA licence | LBMA/ICE; free monthly alternative: IMF primary commodity prices | Daily gold |
