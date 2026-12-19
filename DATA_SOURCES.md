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

## Planned free sources (connectors not built yet)

| Source | Access | Will provide | Docs |
|---|---|---|---|
| BLS Public Data API v2 | Free key (500 queries/day) | CPI detail (education, insurance), regional CPI, CES/LAUS state & metro employment, wages | https://www.bls.gov/developers/ |
| BEA API | Free key | NIPA detail, GDP by state, personal income by state/county, regional price parities (cost of living) | https://apps.bea.gov/api/signup/ |
| U.S. Treasury Fiscal Data | No key | Debt to the penny (daily), auction results/issuance, average interest rates | https://fiscaldata.treasury.gov/api-documentation/ |
| Census APIs | Free key | ACS housing costs and income by state/metro/county, new residential construction/sales, HVS vacancy | https://www.census.gov/data/developers.html |
| FHFA HPI | Download, no key | State, metro (CBSA), county and ZIP house price indexes | https://www.fhfa.gov/data/hpi |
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
