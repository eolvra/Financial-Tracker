# Data Dictionary

_Generated from `backend/app/catalog/*.yaml` by `python -m app.cli gen-docs`. Do not edit by hand:
edit the catalog and regenerate._

Units, frequency and seasonal adjustment below are the catalog's expected values. At ingest
the platform stores the source's own metadata, and the app always displays the source's
version; any mismatch is logged as a data-quality finding.

## Conventions

| Term | Meaning |
|---|---|
| **Observation** | A value published by the source for a date. Dates mark the *start* of the period (2024-01-01 = January 2024 or Q1 2024). |
| **Missing value** | The source published the date with no value (FRED "."). Stored as NULL and shown as a gap; never interpolated. |
| **Vintage** | The value as published at a point in time (`realtime_start`..`realtime_end`). Revisions open a new vintage; old ones are kept. |
| **Derived** | Calculated by this platform from observations: YoY %, period %, annualized %, rebased index, cumulative %, percentiles, spreads between series, FX rebasing, real-wage index. Always labelled "derived". |
| **Hypothetical** | Calculator/scenario output (mortgage, purchasing power with user dates). Never stored as data. |
| **Estimate / model** | Published by the source but model-based (e.g. Chauvet-Piger recession probabilities). Labelled "Model output". |
| **Commercial data** | Non-government data redistributed on FRED (e.g. Realtor.com listings). Labelled "Commercial data". |
| **YoY %** | `(value_t / value_{t-1y} - 1) * 100`, matched by calendar date (daily: within 6 days earlier). |
| **Change in rates** | Percent and percentage-point series change in **percentage points (pp)**, never in %. |
| **Percentile** | Share of observations in the window below the latest value (`scipy.stats.percentileofscore`, kind="mean"). ≥90 very high, ≥75 high, 25-75 normal, ≤25 low, ≤10 very low. |
| **3-month trend** | Rising/falling if the 3-month change exceeds half the median absolute 3-month change in the series' history; otherwise flat. |

## Quality statuses

| Status | Rule |
|---|---|
| Current | Latest observation within the normal publication lag for its frequency (daily ≤6 days, weekly ≤13, monthly ≤95, quarterly ≤230, annual ≤1000) and refreshed within 3 days |
| Delayed | Older than the normal lag (up to 15 / 31 / 150 / 330 / 1300 days), or no successful refresh for >3 days |
| Stale | Older than that |
| Under revision | The source revised stored values in the last 30 days |
| Estimated | Model output published by the source |
| Unavailable | Not available from an integrated free source, or never loaded successfully |
| Not loaded | In the catalog but not fetched yet |


## Dashboard: U.S. Financial Markets

Overview of U.S. stock, bond, credit and money-market conditions and Federal Reserve policy.


### Stock market

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `sp500` | S&P 500 Index | FRED [SP500](https://fred.stlouisfed.org/series/SP500) | Index (price, excludes dividends) | Daily | Price index of 500 large U.S. companies weighted by float-adjusted market capitalization. _Limitations:_ FRED distributes this series under license from S&P Dow Jones Indices and only shows roughly the most recent 10 years of daily closes. It is a price index, so total return (with dividends) is higher. Longer history needs another source. |
| `djia` | Dow Jones Industrial Average | FRED [DJIA](https://fred.stlouisfed.org/series/DJIA) | Index | Daily | Price-weighted average of 30 large U.S. companies. _Limitations:_ Price-weighted (high-priced shares dominate). FRED shows about the last 10 years under license. |
| `nasdaq_composite` | Nasdaq Composite Index | FRED [NASDAQCOM](https://fred.stlouisfed.org/series/NASDAQCOM) | Index (Feb 5, 1971 = 100) | Daily | Market-cap weighted index of all common stocks listed on the Nasdaq exchange. _Limitations:_ Price index; heavy concentration in a few mega-cap companies. |
| `vix` | CBOE Volatility Index (VIX) | FRED [VIXCLS](https://fred.stlouisfed.org/series/VIXCLS) | Index | Daily | Market expectation of 30-day S&P 500 volatility implied by option prices. _Limitations:_ Measures expected volatility, not direction. Spikes are short-lived and mean-reverting. |
| `russell_2000` | Russell 2000 Index | — (no free source identified yet) | Index | Daily | **Unavailable.** FTSE Russell index levels are not distributed on FRED, and no free official API provides them. A market-data source is needed (see DATA_SOURCES.md, "Gaps that may need a paid source"). |
| `equity_valuation` | S&P 500 P/E, forward P/E, dividend yield, earnings | — (planned: SEC EDGAR APIs) | Ratio | Quarterly | **Unavailable.** Index-level valuation and earnings are published by S&P Dow Jones Indices under license. Free route planned via SEC EDGAR company fundamentals (Phase 4); forward P/E needs analyst estimates, which are commercial only. |
| `market_breadth` | Market breadth, advance/decline, new highs/lows, sector performance, concentration | — (planned: SEC EDGAR APIs) | Count / percent | Daily | **Unavailable.** Requires daily prices for every listed stock and sector index levels, which no free official API provides. See DATA_SOURCES.md for options and costs. |


### Treasury yields

_Widget: `yield_curve`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `ust_3m` | 3-Month Treasury Constant Maturity Yield | FRED [DGS3MO](https://fred.stlouisfed.org/series/DGS3MO) | Percent | Daily | Market yield on 3-month U.S. Treasury bills, constant maturity basis. _Limitations:_ Daily market data; no values on market holidays (shown as gaps, not filled). |
| `ust_2y` | 2-Year Treasury Constant Maturity Yield | FRED [DGS2](https://fred.stlouisfed.org/series/DGS2) | Percent | Daily | Market yield on 2-year U.S. Treasury notes, constant maturity basis. _Limitations:_ Market yields move on expectations and can overshoot actual policy. |
| `ust_5y` | 5-Year Treasury Constant Maturity Yield | FRED [DGS5](https://fred.stlouisfed.org/series/DGS5) | Percent | Daily | Market yield on 5-year U.S. Treasury notes. |
| `ust_10y` | 10-Year Treasury Constant Maturity Yield | FRED [DGS10](https://fred.stlouisfed.org/series/DGS10) | Percent | Daily | Market yield on 10-year U.S. Treasury notes, constant maturity basis. _Limitations:_ Reflects inflation expectations, growth expectations and a term premium together; this series alone cannot separate them. |
| `ust_30y` | 30-Year Treasury Constant Maturity Yield | FRED [DGS30](https://fred.stlouisfed.org/series/DGS30) | Percent | Daily | Market yield on 30-year U.S. Treasury bonds. _Limitations:_ The 30-year bond was not issued from Feb 2002 to Feb 2006, so the series has a gap in that period. |
| `spread_10y_2y` | 10-Year minus 2-Year Treasury Spread | FRED [T10Y2Y](https://fred.stlouisfed.org/series/T10Y2Y) | Percentage points | Daily | Difference between 10-year and 2-year constant-maturity Treasury yields. _Limitations:_ An inversion is an indicator, not a prediction. Lags have ranged widely and the curve often re-steepens before a recession begins. |
| `spread_10y_3m` | 10-Year minus 3-Month Treasury Spread | FRED [T10Y3M](https://fred.stlouisfed.org/series/T10Y3M) | Percentage points | Daily | Difference between 10-year and 3-month constant-maturity Treasury yields. _Limitations:_ Same caveats as any curve measure; post-2022 inversion was unusually long. |


### Real yields and inflation compensation

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `tips_10y` | 10-Year TIPS Yield (real) | FRED [DFII10](https://fred.stlouisfed.org/series/DFII10) | Percent | Daily | Market yield on 10-year Treasury Inflation-Protected Securities, i.e. a real (inflation-adjusted) yield. _Limitations:_ Starts in 2003. TIPS liquidity is lower than nominal Treasuries. |
| `tips_5y` | 5-Year TIPS Yield (real) | FRED [DFII5](https://fred.stlouisfed.org/series/DFII5) | Percent | Daily |  |
| `breakeven_10y` | 10-Year Breakeven Inflation Rate | FRED [T10YIE](https://fred.stlouisfed.org/series/T10YIE) | Percent | Daily | 10-year nominal Treasury yield minus 10-year TIPS yield. _Limitations:_ Includes liquidity and inflation-risk premia, so it is not a pure expectation. |
| `breakeven_5y` | 5-Year Breakeven Inflation Rate | FRED [T5YIE](https://fred.stlouisfed.org/series/T5YIE) | Percent | Daily |  |


### Corporate credit

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `ig_yield` | ICE BofA US Corporate Index Effective Yield (investment grade) | FRED [BAMLC0A0CMEY](https://fred.stlouisfed.org/series/BAMLC0A0CMEY) | Percent | Daily | Effective yield of U.S. dollar investment-grade corporate bonds. _Limitations:_ ICE Data Indices licence; FRED may restrict the history it serves for ICE series. The Moody's Baa spread below is a long-history alternative. |
| `hy_yield` | ICE BofA US High Yield Index Effective Yield | FRED [BAMLH0A0HYM2EY](https://fred.stlouisfed.org/series/BAMLH0A0HYM2EY) | Percent | Daily | Effective yield of U.S. dollar below-investment-grade ("junk") corporate bonds. _Limitations:_ ICE Data Indices licence; FRED may restrict the history it serves. |
| `ig_oas` | Investment-Grade Corporate Option-Adjusted Spread | FRED [BAMLC0A0CM](https://fred.stlouisfed.org/series/BAMLC0A0CM) | Percent | Daily | Extra yield of investment-grade corporate bonds over comparable Treasuries. _Limitations:_ ICE Data Indices licence; history on FRED may be limited. |
| `hy_oas` | High-Yield Corporate Option-Adjusted Spread | FRED [BAMLH0A0HYM2](https://fred.stlouisfed.org/series/BAMLH0A0HYM2) | Percent | Daily | Extra yield of high-yield corporate bonds over comparable Treasuries. _Limitations:_ ICE Data Indices licence; history on FRED may be limited. |
| `baa_10y_spread` | Moody's Baa Corporate Yield minus 10-Year Treasury | FRED [BAA10Y](https://fred.stlouisfed.org/series/BAA10Y) | Percent | Daily | Yield on Moody's seasoned Baa corporate bonds minus the 10-year Treasury yield. _Limitations:_ Baa index is a small sample of long-maturity bonds and is not option-adjusted. |


### Federal Reserve and monetary policy

_Widget: `fed_balance_sheet`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `fed_funds_effective` | Effective Federal Funds Rate | FRED [DFF](https://fred.stlouisfed.org/series/DFF) | Percent | Daily | Volume-weighted median rate on overnight unsecured loans between banks (the Fed's policy rate in practice). _Limitations:_ Since 2008 the Fed sets a target range; this rate trades inside it. |
| `fed_target_upper` | Federal Funds Target Range - Upper Limit | FRED [DFEDTARU](https://fred.stlouisfed.org/series/DFEDTARU) | Percent | Daily | _Limitations:_ Begins December 2008 when the Fed moved to a target range. |
| `fed_target_lower` | Federal Funds Target Range - Lower Limit | FRED [DFEDTARL](https://fred.stlouisfed.org/series/DFEDTARL) | Percent | Daily | _Limitations:_ Begins December 2008 when the Fed moved to a target range. |
| `fed_funds_monthly` | Federal Funds Effective Rate (monthly average) | FRED [FEDFUNDS](https://fred.stlouisfed.org/series/FEDFUNDS) | Percent | Monthly | Monthly average of the effective federal funds rate (history back to 1954). |
| `fed_total_assets` | Federal Reserve Total Assets | FRED [WALCL](https://fred.stlouisfed.org/series/WALCL) | Millions of U.S. Dollars | Weekly | Total assets on the Federal Reserve's balance sheet (H.4.1), Wednesday level. _Limitations:_ Starts December 2002. |
| `fed_treasury_holdings` | Fed Holdings of U.S. Treasury Securities | FRED [TREAST](https://fred.stlouisfed.org/series/TREAST) | Millions of U.S. Dollars | Weekly |  |
| `fed_mbs_holdings` | Fed Holdings of Mortgage-Backed Securities | FRED [WSHOMCB](https://fred.stlouisfed.org/series/WSHOMCB) | Millions of U.S. Dollars | Weekly |  |
| `reserve_balances` | Reserve Balances with Federal Reserve Banks | FRED [WRESBAL](https://fred.stlouisfed.org/series/WRESBAL) | Billions of U.S. Dollars | Weekly | Deposits banks hold at the Fed (week average). |
| `fomc_announcements` | FOMC statements and policy changes | — (no free source identified yet) | Event | Daily | **Unavailable.** Planned - will be built from the Federal Reserve's FOMC calendar and press-release feed; rate changes are already visible in the target-range series. |


### Commodities, dollar, debt and financial conditions

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `wti_oil` | Crude Oil Price, WTI | FRED [DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO) | Dollars per Barrel | Daily | Spot price of West Texas Intermediate crude oil at Cushing, Oklahoma (EIA). _Limitations:_ Spot price briefly went negative in April 2020; that is a real observation, not an error. |
| `brent_oil` | Crude Oil Price, Brent - Europe | FRED [DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU) | Dollars per Barrel | Daily |  |
| `gold` | Gold price | — (no free source identified yet) | U.S. Dollars per Troy Ounce | Daily | **Unavailable.** The LBMA gold price series were withdrawn from FRED in 2022 (licensing). A free replacement (e.g. the IMF primary commodity price for gold, monthly) is planned for Phase 2 once verified. |
| `dollar_broad` | Nominal Broad U.S. Dollar Index | FRED [DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS) | Index Jan 2006=100 | Daily | Trade-weighted value of the dollar against a broad group of major U.S. trading partners (Federal Reserve H.10). _Limitations:_ Starts 2006. Nominal - does not adjust for inflation differences (see the real effective exchange rate). |
| `mortgage_30y` | 30-Year Fixed Mortgage Rate (Freddie Mac PMMS) | FRED [MORTGAGE30US](https://fred.stlouisfed.org/series/MORTGAGE30US) | Percent | Weekly | Average 30-year fixed rate on conforming conventional mortgages, from Freddie Mac's weekly survey. _Limitations:_ An average for prime borrowers with ~20% down; individual quotes vary with credit, points and loan size. |
| `nfci` | Chicago Fed National Financial Conditions Index | FRED [NFCI](https://fred.stlouisfed.org/series/NFCI) | Index (0 = average, positive = tighter than average) | Weekly | Weighted average of 105 measures of risk, credit and leverage. _Limitations:_ Model-based composite; values are revised as new data arrive. |
| `stl_fsi` | St. Louis Fed Financial Stress Index | FRED [STLFSI4](https://fred.stlouisfed.org/series/STLFSI4) | Index (0 = normal) | Weekly | Composite of 18 weekly financial series; zero is normal stress. _Limitations:_ Model-based composite. |
| `federal_debt` | Federal Debt - Total Public Debt | FRED [GFDEBTN](https://fred.stlouisfed.org/series/GFDEBTN) | Millions of Dollars | Quarterly | Total public debt of the U.S. federal government (Treasury). _Limitations:_ Quarterly; daily figures are available from Treasury Fiscal Data (planned). |
| `federal_debt_gdp` | Federal Debt as Percent of GDP | FRED [GFDEGDQ188S](https://fred.stlouisfed.org/series/GFDEGDQ188S) | Percent of GDP | Quarterly |  |
| `debt_to_penny` | Total Public Debt Outstanding (daily) | Treasury Fiscal Data API [v2/accounting/od/debt_to_penny?date=record_date&value=tot_pub_debt_out_amt&scale=1e-9](https://fiscaldata.treasury.gov/datasets/) | Billions of Dollars | Daily | Total U.S. public debt outstanding, as published daily in Debt to the Penny. _Limitations:_ Includes intragovernmental holdings (debt the government owes to its own trust funds). |
| `avg_rate_marketable_debt` | Average Interest Rate on Marketable Treasury Debt | Treasury Fiscal Data API [v2/accounting/od/avg_interest_rates?date=record_date&value=avg_interest_rate_amt&filter=security_desc:eq:Total Marketable&period=m&agg=error](https://fiscaldata.treasury.gov/datasets/) | Percent | Monthly | Average interest rate the Treasury pays on its outstanding marketable debt (bills, notes, bonds, TIPS, FRNs). _Limitations:_ Month-end values, dated to the first day of the month. |
| `ust_10y_auction_yield` | 10-Year Treasury Note Auction High Yield | Treasury Fiscal Data API [v1/accounting/od/auctions_query?date=auction_date&value=high_yield&filter=security_type:eq:Note,security_term:eq:10-Year&period=q&agg=last](https://fiscaldata.treasury.gov/datasets/) | Percent | Quarterly | Highest accepted yield at each new 10-year note auction (February, May, August, November). Reopenings are excluded. _Limitations:_ Dated to the first day of the auction's quarter. Since the 1990s there is one new-issue 10-year auction per quarter; in earlier years with more than one, the last auction of the quarter is shown. Reopenings (terms like 9-Year 10-Month) are not included. |
| `ust_10y_auction_btc` | 10-Year Treasury Note Auction Bid-to-Cover Ratio | Treasury Fiscal Data API [v1/accounting/od/auctions_query?date=auction_date&value=bid_to_cover_ratio&filter=security_type:eq:Note,security_term:eq:10-Year&period=q&agg=last](https://fiscaldata.treasury.gov/datasets/) | Ratio | Quarterly | Dollar amount of bids received divided by the amount sold at each new 10-year note auction. _Limitations:_ One auction per quarter (the last one where a quarter had several, before the 1990s); a single auction can be noisy. Reopenings excluded. |


## Dashboard: Currency & Global Purchasing Power

How currencies, inflation and purchasing power compare across countries, with the U.S. as the reference point.


### Exchange rates against the U.S. dollar

_Widget: `fx_compare`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `fx_aud` | U.S. Dollars to Australian Dollar | FRED [DEXUSAL](https://fred.stlouisfed.org/series/DEXUSAL) | U.S. Dollars to One Australian Dollar | Daily | _Quoted usd per foreign._ |
| `fx_brl` | Brazilian Reals to U.S. Dollar | FRED [DEXBZUS](https://fred.stlouisfed.org/series/DEXBZUS) | Brazilian Reals to One U.S. Dollar | Daily | _Limitations:_ Begins 1995 (the real was introduced in 1994). _Quoted foreign per usd._ |
| `fx_cad` | Canadian Dollars to U.S. Dollar | FRED [DEXCAUS](https://fred.stlouisfed.org/series/DEXCAUS) | Canadian Dollars to One U.S. Dollar | Daily | _Quoted foreign per usd._ |
| `fx_cny` | Chinese Yuan Renminbi to U.S. Dollar | FRED [DEXCHUS](https://fred.stlouisfed.org/series/DEXCHUS) | Chinese Yuan Renminbi to One U.S. Dollar | Daily | _Limitations:_ The renminbi is managed against a basket; movements are policy-influenced. _Quoted foreign per usd._ |
| `fx_eur` | U.S. Dollars to Euro | FRED [DEXUSEU](https://fred.stlouisfed.org/series/DEXUSEU) | U.S. Dollars to One Euro | Daily | _Limitations:_ Begins January 1999 with the euro. _Quoted usd per foreign._ |
| `fx_inr` | Indian Rupees to U.S. Dollar | FRED [DEXINUS](https://fred.stlouisfed.org/series/DEXINUS) | Indian Rupees to One U.S. Dollar | Daily | _Quoted foreign per usd._ |
| `fx_jpy` | Japanese Yen to U.S. Dollar | FRED [DEXJPUS](https://fred.stlouisfed.org/series/DEXJPUS) | Japanese Yen to One U.S. Dollar | Daily | _Quoted foreign per usd._ |
| `fx_mxn` | Mexican Pesos to U.S. Dollar | FRED [DEXMXUS](https://fred.stlouisfed.org/series/DEXMXUS) | Mexican Pesos to One U.S. Dollar | Daily | _Limitations:_ Begins 1993 after the 1,000-to-1 peso redenomination. _Quoted foreign per usd._ |
| `fx_chf` | Swiss Francs to U.S. Dollar | FRED [DEXSZUS](https://fred.stlouisfed.org/series/DEXSZUS) | Swiss Francs to One U.S. Dollar | Daily | _Quoted foreign per usd._ |
| `fx_gbp` | U.S. Dollars to U.K. Pound Sterling | FRED [DEXUSUK](https://fred.stlouisfed.org/series/DEXUSUK) | U.S. Dollars to One British Pound | Daily | _Quoted usd per foreign._ |


### Real and effective exchange rates

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `us_reer` | Real Broad Effective Exchange Rate for United States (BIS) | FRED [RBUSBIS](https://fred.stlouisfed.org/series/RBUSBIS) | Index 2020=100 | Monthly | Trade-weighted value of the dollar adjusted for relative consumer prices (Bank for International Settlements). _Limitations:_ Index level only - compare changes over time, not levels across countries. |
| `dollar_broad` | Nominal Broad U.S. Dollar Index | FRED [DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS) | Index Jan 2006=100 | Daily | Trade-weighted value of the dollar against a broad group of major U.S. trading partners (Federal Reserve H.10). _Limitations:_ Starts 2006. Nominal - does not adjust for inflation differences (see the real effective exchange rate). |


### Purchasing power across countries

_Widget: `world_compare`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `intl_inflation_wages` | Cross-country wages and housing affordability | — (planned: OECD Data Explorer API) | Various | Annual | **Unavailable.** Planned - OECD average annual wages (PPP) and house-price-to-income ratios, available for OECD members only. Cross-country GDP per person, price levels, PPP rates and inflation for every country are in the comparison above (World Bank). |


## Dashboard: Inflation & Cost of Living

The real impact of inflation on household purchasing power.


### Inflation measures

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `cpi` | Consumer Price Index for All Urban Consumers (CPI-U) | FRED [CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL) | Index 1982-1984=100 | Monthly | Average change in prices paid by urban consumers for a basket of goods and services (BLS), seasonally adjusted. _Limitations:_ The index level is shown as published; inflation rates (YoY %) are derived by this platform. Seasonally adjusted values are revised each February for five years. _ALFRED vintages stored._ |
| `core_cpi` | CPI less Food and Energy (Core CPI) | FRED [CPILFESL](https://fred.stlouisfed.org/series/CPILFESL) | Index 1982-1984=100 | Monthly | CPI excluding the volatile food and energy categories. _Limitations:_ Households still pay for food and energy; core is a trend measure, not a cost-of-living measure. _ALFRED vintages stored._ |
| `pce_price` | PCE Price Index | FRED [PCEPI](https://fred.stlouisfed.org/series/PCEPI) | Index 2017=100 | Monthly | Price index for personal consumption expenditures (BEA). _Limitations:_ Broader coverage than CPI (includes spending on behalf of households, e.g. employer health insurance); revised more heavily than CPI. _ALFRED vintages stored._ |
| `core_pce_price` | PCE Price Index excluding Food and Energy (Core PCE) | FRED [PCEPILFE](https://fred.stlouisfed.org/series/PCEPILFE) | Index 2017=100 | Monthly | Core PCE price index; the Fed's main gauge of underlying inflation. _ALFRED vintages stored._ |
| `ppi_final_demand` | Producer Price Index - Final Demand | FRED [PPIFIS](https://fred.stlouisfed.org/series/PPIFIS) | Index Nov 2009=100 | Monthly | Prices received by domestic producers for goods, services and construction sold for final demand. _Limitations:_ Begins November 2009. For longer history see PPI All Commodities. |
| `ppi_all_commodities` | Producer Price Index - All Commodities | FRED [PPIACO](https://fred.stlouisfed.org/series/PPIACO) | Index 1982=100 | Monthly |  |


### Inflation expectations

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `breakeven_5y` | 5-Year Breakeven Inflation Rate | FRED [T5YIE](https://fred.stlouisfed.org/series/T5YIE) | Percent | Daily |  |
| `breakeven_10y` | 10-Year Breakeven Inflation Rate | FRED [T10YIE](https://fred.stlouisfed.org/series/T10YIE) | Percent | Daily | 10-year nominal Treasury yield minus 10-year TIPS yield. _Limitations:_ Includes liquidity and inflation-risk premia, so it is not a pure expectation. |
| `umich_inflation_expectations` | University of Michigan Inflation Expectation (1-year) | FRED [MICH](https://fred.stlouisfed.org/series/MICH) | Percent | Monthly | Median expected price change over the next 12 months from the University of Michigan consumer survey. _Limitations:_ Survey of households; sensitive to gasoline prices and survey method changes (web survey from 2024). |


### Price changes by category

_Widget: `category_inflation`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `cpi_shelter` | CPI - Shelter | FRED [CUSR0000SAH1](https://fred.stlouisfed.org/series/CUSR0000SAH1) | Index 1982-1984=100 | Monthly | _Limitations:_ Shelter is mostly rent and owners' equivalent rent, which lag market rents by roughly a year. |
| `cpi_food` | CPI - Food | FRED [CPIUFDSL](https://fred.stlouisfed.org/series/CPIUFDSL) | Index 1982-1984=100 | Monthly |  |
| `cpi_energy` | CPI - Energy | FRED [CPIENGSL](https://fred.stlouisfed.org/series/CPIENGSL) | Index 1982-1984=100 | Monthly |  |
| `cpi_transportation` | CPI - Transportation | FRED [CPITRNSL](https://fred.stlouisfed.org/series/CPITRNSL) | Index 1982-1984=100 | Monthly |  |
| `cpi_medical` | CPI - Medical Care | FRED [CPIMEDSL](https://fred.stlouisfed.org/series/CPIMEDSL) | Index 1982-1984=100 | Monthly |  |
| `cpi_medical_services` | CPI - Medical Care Services | FRED [CUSR0000SAM2](https://fred.stlouisfed.org/series/CUSR0000SAM2) | Index 1982-1984=100 | Monthly |  |
| `cpi_education_communication` | CPI - Education and Communication | FRED [CUSR0000SAE1](https://fred.stlouisfed.org/series/CUSR0000SAE1) | Index 1982-1984=100 | Monthly | _Limitations:_ Begins 1993. BLS publishes education alone in separate series (to be added). |
| `cpi_motor_insurance` | CPI - Motor Vehicle Insurance | Bureau of Labor Statistics Public Data API [CUSR0000SETE](https://data.bls.gov/timeseries/CUSR0000SETE) | Index 1982-1984=100 | Monthly | Consumer price index for motor vehicle insurance premiums, seasonally adjusted, loaded directly from BLS. _Limitations:_ Not carried by FRED; comes straight from the BLS API. BLS has no vintage archive, so revisions are tracked from the first load. |
| `cpi_recreation` | CPI - Recreation | FRED [CPIRECSL](https://fred.stlouisfed.org/series/CPIRECSL) | Index 1982-1984=100 | Monthly | _Limitations:_ Begins 1993. |
| `cpi_apparel` | CPI - Apparel | FRED [CPIAPPSL](https://fred.stlouisfed.org/series/CPIAPPSL) | Index 1982-1984=100 | Monthly |  |
| `cpi_other` | CPI - Other Goods and Services | FRED [CPIOGSSL](https://fred.stlouisfed.org/series/CPIOGSSL) | Index 1982-1984=100 | Monthly |  |


### Detailed CPI items (direct from BLS)

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `cpi_rent` | CPI - Rent of Primary Residence | Bureau of Labor Statistics Public Data API [CUSR0000SEHA](https://data.bls.gov/timeseries/CUSR0000SEHA) | Index 1982-1984=100 | Monthly | What tenants pay for rent, seasonally adjusted. Seasonally adjusted; loaded directly from BLS. |
| `cpi_oer` | CPI - Owners' Equivalent Rent of Residences | Bureau of Labor Statistics Public Data API [CUSR0000SEHC](https://data.bls.gov/timeseries/CUSR0000SEHC) | Index Dec 1982=100 | Monthly | BLS estimate of what owners would pay to rent their own homes; the largest single CPI item. Seasonally adjusted; loaded directly from BLS. |
| `cpi_food_home` | CPI - Food at Home | Bureau of Labor Statistics Public Data API [CUSR0000SAF11](https://data.bls.gov/timeseries/CUSR0000SAF11) | Index 1982-1984=100 | Monthly | Grocery prices. Seasonally adjusted; loaded directly from BLS. |
| `cpi_food_away` | CPI - Food Away from Home | Bureau of Labor Statistics Public Data API [CUSR0000SEFV](https://data.bls.gov/timeseries/CUSR0000SEFV) | Index 1982-1984=100 | Monthly | Restaurant and takeout prices. Seasonally adjusted; loaded directly from BLS. |
| `cpi_electricity` | CPI - Electricity | Bureau of Labor Statistics Public Data API [CUSR0000SEHF01](https://data.bls.gov/timeseries/CUSR0000SEHF01) | Index 1982-1984=100 | Monthly | Household electricity prices. Seasonally adjusted; loaded directly from BLS. |
| `cpi_gasoline` | CPI - Gasoline (All Types) | Bureau of Labor Statistics Public Data API [CUSR0000SETB01](https://data.bls.gov/timeseries/CUSR0000SETB01) | Index 1982-1984=100 | Monthly | Retail gasoline prices. Seasonally adjusted; loaded directly from BLS. |
| `cpi_new_vehicles` | CPI - New Vehicles | Bureau of Labor Statistics Public Data API [CUSR0000SETA01](https://data.bls.gov/timeseries/CUSR0000SETA01) | Index 1982-1984=100 | Monthly | New car and truck prices. Seasonally adjusted; loaded directly from BLS. |
| `cpi_used_vehicles` | CPI - Used Cars and Trucks | Bureau of Labor Statistics Public Data API [CUSR0000SETA02](https://data.bls.gov/timeseries/CUSR0000SETA02) | Index 1982-1984=100 | Monthly | Used car and truck prices. Seasonally adjusted; loaded directly from BLS. |
| `cpi_services_ex_energy` | CPI - Services Less Energy Services | Bureau of Labor Statistics Public Data API [CUSR0000SASLE](https://data.bls.gov/timeseries/CUSR0000SASLE) | Index 1982-1984=100 | Monthly | Core services prices, which tend to move slowly and track wages. Seasonally adjusted; loaded directly from BLS. |


### Income and purchasing power

_Widget: `purchasing_power_calculator`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `avg_hourly_earnings` | Average Hourly Earnings, Total Private | FRED [CES0500000003](https://fred.stlouisfed.org/series/CES0500000003) | Dollars per Hour | Monthly | Average hourly earnings of all private-sector employees (BLS payroll survey), nominal. _Limitations:_ Begins March 2006. Nominal dollars; composition shifts (e.g. low-wage job losses in 2020) can raise the average without any worker getting a raise. _ALFRED vintages stored._ |
| `ahe_production_nonsupervisory` | Average Hourly Earnings - Production and Nonsupervisory Employees | Bureau of Labor Statistics Public Data API [CES0500000008](https://data.bls.gov/timeseries/CES0500000008) | Dollars per Hour | Monthly | Average hourly earnings of the roughly 80% of private workers who are not managers. _Limitations:_ Averages shift when the mix of jobs changes (e.g. low-wage job losses raise the average). |
| `eci_total_comp` | Employment Cost Index - Total Compensation, Civilian Workers | Bureau of Labor Statistics Public Data API [CIS1010000000000I](https://data.bls.gov/timeseries/CIS1010000000000I) | Index Dec 2005=100 | Quarterly | Cost of employee compensation (wages and benefits) for a fixed mix of jobs, seasonally adjusted. |
| `real_weekly_earnings` | Real Median Weekly Earnings (full-time workers) | FRED [LES1252881600Q](https://fred.stlouisfed.org/series/LES1252881600Q) | 1982-84 CPI Adjusted Dollars | Quarterly |  |
| `median_household_income_real` | Real Median Household Income | FRED [MEHOINUSA672N](https://fred.stlouisfed.org/series/MEHOINUSA672N) | 2023 CPI-U-RS Adjusted Dollars | Annual | Inflation-adjusted median household income (Census CPS ASEC). _Limitations:_ Annual, published each September for the prior year; the base year of the dollars changes with each release. |
| `median_household_income_nominal` | Median Household Income (nominal) | FRED [MEHOINUSA646N](https://fred.stlouisfed.org/series/MEHOINUSA646N) | Current Dollars | Annual |  |
| `pce_nominal` | Personal Consumption Expenditures (nominal) | FRED [PCE](https://fred.stlouisfed.org/series/PCE) | Billions of Dollars (SAAR) | Monthly |  |
| `savings_rate` | Personal Saving Rate | FRED [PSAVERT](https://fred.stlouisfed.org/series/PSAVERT) | Percent of disposable income | Monthly | Personal saving as a share of disposable personal income (BEA). _Limitations:_ Heavily revised in annual and comprehensive BEA updates. |
| `debt_service_ratio` | Household Debt Service Payments as % of Disposable Income | FRED [TDSP](https://fred.stlouisfed.org/series/TDSP) | Percent | Quarterly |  |


## Dashboard: U.S. Housing Market

National housing conditions now; state, metro and county drill-down as those sources are integrated.


### Home prices

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `case_shiller_national` | S&P CoreLogic Case-Shiller U.S. National Home Price Index | FRED [CSUSHPINSA](https://fred.stlouisfed.org/series/CSUSHPINSA) | Index Jan 2000=100 | Monthly | Repeat-sales index of single-family home prices (not seasonally adjusted). _Limitations:_ Published with a ~2 month lag; not seasonally adjusted, so compare year-over-year. |
| `fhfa_hpi` | FHFA All-Transactions House Price Index (U.S.) | FRED [USSTHPI](https://fred.stlouisfed.org/series/USSTHPI) | Index 1980:Q1=100 | Quarterly | Repeat-sales/refinance appraisal index for homes with conforming mortgages (FHFA). _Limitations:_ Covers only Fannie Mae/Freddie Mac conforming loans; excludes jumbo and cash purchases. |
| `fhfa_po_usa` | FHFA House Price Index (purchase-only, monthly) - United States | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=USA&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, United States, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `median_price_houses_sold` | Median Sales Price of Houses Sold for the U.S. | FRED [MSPUS](https://fred.stlouisfed.org/series/MSPUS) | Dollars | Quarterly | Median price of new houses sold (Census/HUD). _Limitations:_ New homes only; the mix of homes sold changes each quarter, so medians can move without any home changing value. |
| `median_price_new_houses` | Median Sales Price for New Houses Sold | FRED [MSPNHSUS](https://fred.stlouisfed.org/series/MSPNHSUS) | Dollars | Monthly |  |
| `median_price_existing` | Median existing-home sales price | — (no free source identified yet) | Dollars | Monthly | **Unavailable.** Published by the National Association of Realtors; full history is not freely distributed via API. See DATA_SOURCES.md. |


### Home prices by region (FHFA, Census divisions)

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `fhfa_po_ne` | FHFA House Price Index (purchase-only, monthly) - New England | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_NE&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, New England, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_ma` | FHFA House Price Index (purchase-only, monthly) - Middle Atlantic | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_MA&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, Middle Atlantic, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_enc` | FHFA House Price Index (purchase-only, monthly) - East North Central | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_ENC&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, East North Central, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_wnc` | FHFA House Price Index (purchase-only, monthly) - West North Central | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_WNC&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, West North Central, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_sa` | FHFA House Price Index (purchase-only, monthly) - South Atlantic | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_SA&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, South Atlantic, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_esc` | FHFA House Price Index (purchase-only, monthly) - East South Central | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_ESC&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, East South Central, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_wsc` | FHFA House Price Index (purchase-only, monthly) - West South Central | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_WSC&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, West South Central, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_mt` | FHFA House Price Index (purchase-only, monthly) - Mountain | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_MT&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, Mountain, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |
| `fhfa_po_pac` | FHFA House Price Index (purchase-only, monthly) - Pacific | FHFA House Price Index [hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=DV_PAC&index=index_sa](https://www.fhfa.gov/data/hpi/datasets) | Index Jan 1991=100 | Monthly | Repeat-sales price index for single-family homes with Fannie Mae or Freddie Mac purchase mortgages, Pacific, seasonally adjusted. _Limitations:_ Conforming-loan purchases only: excludes cash sales and jumbo loans, so it understates price swings in expensive markets. |


### Supply and construction

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `housing_starts` | Housing Starts - Total | FRED [HOUST](https://fred.stlouisfed.org/series/HOUST) | Thousands of Units (SAAR) | Monthly | _ALFRED vintages stored._ |
| `housing_starts_single` | Housing Starts - Single-Family | FRED [HOUST1F](https://fred.stlouisfed.org/series/HOUST1F) | Thousands of Units, Seasonally Adjusted Annual Rate | Monthly | Single-family housing starts at a seasonally adjusted annual rate (Census New Residential Construction, via FRED). _Limitations:_ Taken from FRED because the Census API code for single-family starts did not match on the first live test (2026-12-19). |
| `building_permits` | New Private Housing Units Authorized by Building Permits | FRED [PERMIT](https://fred.stlouisfed.org/series/PERMIT) | Thousands of Units (SAAR) | Monthly |  |
| `housing_completions` | New Privately-Owned Housing Units Completed | FRED [COMPUTSA](https://fred.stlouisfed.org/series/COMPUTSA) | Thousands of Units (SAAR) | Monthly |  |
| `units_under_construction` | Housing Units Under Construction | Census Bureau APIs [resconst?category_code=UNDERCONST&data_type_code=TOTAL&seasonally_adj=yes&time_slot_id=0&for=us:*](https://www.census.gov/economic-indicators/) | Thousands of Units | Monthly | Privately owned housing units under construction at the end of the month, seasonally adjusted (Census New Residential Construction). |
| `new_home_months_supply` | Monthly Supply of New Houses | FRED [MSACSR](https://fred.stlouisfed.org/series/MSACSR) | Months of supply | Monthly |  |
| `homeowner_vacancy` | Homeowner Vacancy Rate | FRED [RHVRUSQ156N](https://fred.stlouisfed.org/series/RHVRUSQ156N) | Percent | Quarterly |  |
| `rental_vacancy` | Rental Vacancy Rate | FRED [RRVRUSQ156N](https://fred.stlouisfed.org/series/RRVRUSQ156N) | Percent | Quarterly |  |


### Sales

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `new_home_sales` | New One Family Houses Sold | FRED [HSN1F](https://fred.stlouisfed.org/series/HSN1F) | Thousands (SAAR) | Monthly |  |
| `existing_home_sales` | Existing Home Sales | FRED [EXHOSLUSM495S](https://fred.stlouisfed.org/series/EXHOSLUSM495S) | Number of Units (SAAR) | Monthly | _Limitations:_ Source is the National Association of Realtors; FRED only carries roughly the latest 13 months under the NAR licence. |


### Listing market (commercial data)

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `active_listings` | Active Listing Count (Realtor.com) | FRED [ACTLISCOUUS](https://fred.stlouisfed.org/series/ACTLISCOUUS) | Level | Monthly | _Limitations:_ Commercial listing data from Realtor.com (not official statistics). Begins July 2016. _Commercial data._ |
| `new_listings` | New Listing Count (Realtor.com) | FRED [NEWLISCOUUS](https://fred.stlouisfed.org/series/NEWLISCOUUS) | Level | Monthly | _Limitations:_ Commercial listing data from Realtor.com. Begins July 2016. _Commercial data._ |
| `days_on_market` | Median Days on Market (Realtor.com) | FRED [MEDDAYONMARUS](https://fred.stlouisfed.org/series/MEDDAYONMARUS) | Days | Monthly | _Limitations:_ Commercial listing data from Realtor.com. Begins July 2016. _Commercial data._ |
| `price_reduced_count` | Price Reduced Count (Realtor.com) | FRED [PRIREDCOUUS](https://fred.stlouisfed.org/series/PRIREDCOUUS) | Level | Monthly | _Limitations:_ Commercial listing data from Realtor.com. Begins July 2016. _Commercial data._ |
| `median_listing_price` | Median Listing Price (Realtor.com) | FRED [MEDLISPRIUS](https://fred.stlouisfed.org/series/MEDLISPRIUS) | U.S. Dollars | Monthly | _Limitations:_ Asking prices from Realtor.com, not transaction prices. Begins July 2016. _Commercial data._ |


### Mortgage and credit conditions

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `mortgage_30y` | 30-Year Fixed Mortgage Rate (Freddie Mac PMMS) | FRED [MORTGAGE30US](https://fred.stlouisfed.org/series/MORTGAGE30US) | Percent | Weekly | Average 30-year fixed rate on conforming conventional mortgages, from Freddie Mac's weekly survey. _Limitations:_ An average for prime borrowers with ~20% down; individual quotes vary with credit, points and loan size. |
| `mortgage_15y` | 15-Year Fixed Mortgage Rate (Freddie Mac PMMS) | FRED [MORTGAGE15US](https://fred.stlouisfed.org/series/MORTGAGE15US) | Percent | Weekly | Average 15-year fixed rate from Freddie Mac's weekly survey. |
| `mortgage_delinquency` | Delinquency Rate on Single-Family Residential Mortgages (commercial banks) | FRED [DRSFRMACBS](https://fred.stlouisfed.org/series/DRSFRMACBS) | Percent | Quarterly | _Limitations:_ Loans held by commercial banks only; excludes loans held by Fannie/Freddie securities and non-banks. |
| `housing_market_gaps` | Pending sales, sale-to-list ratio, mortgage applications, foreclosures/REO, negative equity | — (planned: HUD User datasets) | Various | Monthly | **Unavailable.** Published by NAR, MBA, ATTOM, CoreLogic and listing portals, mostly under commercial licences. Free partial alternatives (NY Fed Household Debt and Credit report, Redfin/Zillow research downloads) will be evaluated; see DATA_SOURCES.md. |


## Dashboard: Economic Health & Recession Monitor

The overall health of the U.S. economy and developing weaknesses.


### Recession monitor

_Widget: `recession_panel`._

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `sahm_rule_realtime` | Real-time Sahm Rule Recession Indicator | FRED [SAHMREALTIME](https://fred.stlouisfed.org/series/SAHMREALTIME) | Percentage points | Monthly | 3-month average unemployment rate minus its low over the prior 12 months, computed with the data available at each point in time. _Limitations:_ Triggered in 2024 without a recession being declared; immigration-driven labor force growth can raise unemployment without layoffs. An indicator, not a forecast. |
| `spread_10y_3m` | 10-Year minus 3-Month Treasury Spread | FRED [T10Y3M](https://fred.stlouisfed.org/series/T10Y3M) | Percentage points | Daily | Difference between 10-year and 3-month constant-maturity Treasury yields. _Limitations:_ Same caveats as any curve measure; post-2022 inversion was unusually long. |
| `spread_10y_2y` | 10-Year minus 2-Year Treasury Spread | FRED [T10Y2Y](https://fred.stlouisfed.org/series/T10Y2Y) | Percentage points | Daily | Difference between 10-year and 2-year constant-maturity Treasury yields. _Limitations:_ An inversion is an indicator, not a prediction. Lags have ranged widely and the curve often re-steepens before a recession begins. |
| `initial_claims` | Initial Claims for Unemployment Insurance | FRED [ICSA](https://fred.stlouisfed.org/series/ICSA) | Number | Weekly | New weekly filings for unemployment benefits (Department of Labor). _Limitations:_ Volatile week to week and distorted around holidays; a 4-week average is more reliable. _ALFRED vintages stored._ |
| `recession_probability` | Smoothed U.S. Recession Probabilities (Chauvet-Piger model) | FRED [RECPROUSM156N](https://fred.stlouisfed.org/series/RECPROUSM156N) | Percent | Monthly | Probability that the U.S. was in recession in a given month, from a dynamic-factor Markov-switching model using payrolls, industrial production, real income and real sales. _Limitations:_ Model output (not an observation), published with a ~2 month lag, and revised. _Model data._ |
| `nber_recession` | NBER Recession Indicator (monthly) | FRED [USREC](https://fred.stlouisfed.org/series/USREC) | 1 = recession, 0 = expansion | Monthly | NBER-based recession indicator; 1 for months from the period following the peak through the trough. _Limitations:_ NBER dates recessions after the fact, often 6-18 months later. The current month is 0 until NBER announces otherwise. |
| `leading_index` | Conference Board Leading Economic Index | — (no free source identified yet) | Index | Monthly | **Unavailable.** Proprietary to The Conference Board (subscription). Components such as claims, permits, the yield curve and sentiment are tracked individually instead. |


### Economic growth

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `real_gdp_growth` | Real GDP Growth (annualized quarterly rate) | FRED [A191RL1Q225SBEA](https://fred.stlouisfed.org/series/A191RL1Q225SBEA) | Percent change from preceding period, seasonally adjusted annual rate | Quarterly | Quarter-over-quarter change in inflation-adjusted GDP, expressed at an annual rate (BEA). _Limitations:_ Annualized - a 0.5% quarterly change shows as about 2%. First estimates are revised substantially (advance, second, third, and annual revisions). _ALFRED vintages stored._ |
| `real_gdp` | Real Gross Domestic Product | FRED [GDPC1](https://fred.stlouisfed.org/series/GDPC1) | Billions of Chained 2017 Dollars (SAAR) | Quarterly | _ALFRED vintages stored._ |
| `nominal_gdp` | Gross Domestic Product (nominal) | FRED [GDP](https://fred.stlouisfed.org/series/GDP) | Billions of Dollars (SAAR) | Quarterly |  |
| `real_gdp_per_capita` | Real GDP per Capita | FRED [A939RX0Q048SBEA](https://fred.stlouisfed.org/series/A939RX0Q048SBEA) | Chained 2017 Dollars | Quarterly |  |
| `real_pce` | Real Personal Consumption Expenditures | FRED [PCEC96](https://fred.stlouisfed.org/series/PCEC96) | Billions of Chained 2017 Dollars (SAAR) | Monthly |  |
| `real_private_investment` | Real Gross Private Domestic Investment | FRED [GPDIC1](https://fred.stlouisfed.org/series/GPDIC1) | Billions of Chained 2017 Dollars (SAAR) | Quarterly |  |
| `real_government_spending` | Real Government Consumption Expenditures and Gross Investment | FRED [GCEC1](https://fred.stlouisfed.org/series/GCEC1) | Billions of Chained 2017 Dollars (SAAR) | Quarterly |  |
| `trade_balance` | Trade Balance - Goods and Services | FRED [BOPGSTB](https://fred.stlouisfed.org/series/BOPGSTB) | Millions of Dollars | Monthly |  |


### What is driving growth (BEA)

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `gdp_growth_bea` | Real GDP Growth (BEA direct) | Bureau of Economic Analysis API [NIPA/T10101/Q/1?desc=Gross domestic product](https://apps.bea.gov/iTable/?reqid=19&step=2&isuri=1&categories=survey) | Percent Change from Preceding Period, Seasonally Adjusted Annual Rate | Quarterly | Real GDP growth, annualized, from BEA NIPA table 1.1.1 line 1. Same concept as the FRED series, loaded directly so new estimates appear on release day. _Limitations:_ The FRED copy keeps ALFRED vintage history; this direct copy tracks revisions from first load. |
| `gdp_contrib_pce` | Contribution to Real GDP Growth - Consumer spending | Bureau of Economic Analysis API [NIPA/T10102/Q/2?desc=Personal consumption expenditures](https://apps.bea.gov/iTable/?reqid=19&step=2&isuri=1&categories=survey) | Percentage Points at an Annual Rate | Quarterly | How many percentage points of annualized real GDP growth came from consumer spending (BEA NIPA table 1.1.2, line 2). _Limitations:_ Quarterly, revised twice after the first estimate and again in annual updates. Revisions are tracked from first load. |
| `gdp_contrib_investment` | Contribution to Real GDP Growth - Business and housing investment | Bureau of Economic Analysis API [NIPA/T10102/Q/7?desc=Gross private domestic investment](https://apps.bea.gov/iTable/?reqid=19&step=2&isuri=1&categories=survey) | Percentage Points at an Annual Rate | Quarterly | How many percentage points of annualized real GDP growth came from business and housing investment (BEA NIPA table 1.1.2, line 7). _Limitations:_ Quarterly, revised twice after the first estimate and again in annual updates. Revisions are tracked from first load. |
| `gdp_contrib_government` | Contribution to Real GDP Growth - Government spending | Bureau of Economic Analysis API [NIPA/T10102/Q/22?desc=Government consumption expenditures and gross investment](https://apps.bea.gov/iTable/?reqid=19&step=2&isuri=1&categories=survey) | Percentage Points at an Annual Rate | Quarterly | How many percentage points of annualized real GDP growth came from government spending (BEA NIPA table 1.1.2, line 22). _Limitations:_ Quarterly, revised twice after the first estimate and again in annual updates. Revisions are tracked from first load. |
| `gdp_contrib_net_exports` | Contribution to Real GDP Growth - Net exports | Bureau of Economic Analysis API [NIPA/T10102/Q/15?desc=Net exports of goods and services](https://apps.bea.gov/iTable/?reqid=19&step=2&isuri=1&categories=survey) | Percentage Points at an Annual Rate | Quarterly | How many percentage points of annualized real GDP growth came from net exports (BEA NIPA table 1.1.2, line 15). _Limitations:_ Quarterly, revised twice after the first estimate and again in annual updates. Revisions are tracked from first load. |


### Employment

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `unemployment_rate` | Unemployment Rate | FRED [UNRATE](https://fred.stlouisfed.org/series/UNRATE) | Percent | Monthly | Share of the labor force without a job and actively looking (BLS household survey). _Limitations:_ Survey-based with a margin of error of roughly +/-0.2 percentage points month to month. Does not count discouraged workers. _ALFRED vintages stored._ |
| `nonfarm_payrolls` | All Employees, Total Nonfarm (payrolls) | FRED [PAYEMS](https://fred.stlouisfed.org/series/PAYEMS) | Thousands of Persons | Monthly | Number of jobs on employer payrolls (BLS establishment survey). _Limitations:_ Revised in each of the following two months and benchmarked annually; first prints can differ materially. _ALFRED vintages stored._ |
| `initial_claims` | Initial Claims for Unemployment Insurance | FRED [ICSA](https://fred.stlouisfed.org/series/ICSA) | Number | Weekly | New weekly filings for unemployment benefits (Department of Labor). _Limitations:_ Volatile week to week and distorted around holidays; a 4-week average is more reliable. _ALFRED vintages stored._ |
| `continuing_claims` | Continued Claims (Insured Unemployment) | FRED [CCSA](https://fred.stlouisfed.org/series/CCSA) | Number | Weekly |  |
| `participation_rate` | Labor Force Participation Rate | FRED [CIVPART](https://fred.stlouisfed.org/series/CIVPART) | Percent | Monthly |  |
| `employment_population` | Employment-Population Ratio | FRED [EMRATIO](https://fred.stlouisfed.org/series/EMRATIO) | Percent | Monthly |  |
| `job_openings` | Job Openings (JOLTS) | FRED [JTSJOL](https://fred.stlouisfed.org/series/JTSJOL) | Thousands | Monthly | _Limitations:_ Begins December 2000; survey response rates have fallen. |
| `quits_rate` | Quits Rate (JOLTS) | FRED [JTSQUR](https://fred.stlouisfed.org/series/JTSQUR) | Percent | Monthly |  |
| `avg_hourly_earnings` | Average Hourly Earnings, Total Private | FRED [CES0500000003](https://fred.stlouisfed.org/series/CES0500000003) | Dollars per Hour | Monthly | Average hourly earnings of all private-sector employees (BLS payroll survey), nominal. _Limitations:_ Begins March 2006. Nominal dollars; composition shifts (e.g. low-wage job losses in 2020) can raise the average without any worker getting a raise. _ALFRED vintages stored._ |
| `u6_rate` | U-6 Unemployment Rate (incl. part-time for economic reasons and marginally attached) | Bureau of Labor Statistics Public Data API [LNS13327709](https://data.bls.gov/timeseries/LNS13327709) | Percent | Monthly | Broadest official unemployment measure: adds discouraged and marginally attached workers and people working part time who want full-time work. |


### Business and consumer conditions

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `ism_pmi` | ISM Manufacturing and Services PMI | — (no free source identified yet) | Index | Monthly | **Unavailable.** The Institute for Supply Management withdrew its PMI data from FRED in 2016 and licenses it commercially. Free alternatives planned - regional Federal Reserve manufacturing surveys (e.g. Philadelphia, Empire State). |
| `industrial_production` | Industrial Production Index | FRED [INDPRO](https://fred.stlouisfed.org/series/INDPRO) | Index 2017=100 | Monthly | _ALFRED vintages stored._ |
| `capacity_utilization` | Capacity Utilization - Total Industry | FRED [TCU](https://fred.stlouisfed.org/series/TCU) | Percent of capacity | Monthly |  |
| `retail_sales` | Advance Retail Sales - Retail Trade and Food Services | FRED [RSAFS](https://fred.stlouisfed.org/series/RSAFS) | Millions of Dollars | Monthly | _Limitations:_ Nominal - part of any increase is inflation. Advance estimates are revised. _ALFRED vintages stored._ |
| `real_retail_sales` | Advance Real Retail and Food Services Sales | FRED [RRSFS](https://fred.stlouisfed.org/series/RRSFS) | Millions of 1982-84 CPI Adjusted Dollars | Monthly |  |
| `consumer_sentiment` | University of Michigan Consumer Sentiment | FRED [UMCSENT](https://fred.stlouisfed.org/series/UMCSENT) | Index 1966:Q1=100 | Monthly | _Limitations:_ FRED may lag the newest release by one month under the survey's licence; the Conference Board Consumer Confidence index is commercial and not included. |
| `business_confidence_oecd` | Business Tendency Surveys - Manufacturing Confidence (OECD, U.S.) | FRED [BSCICP03USM665S](https://fred.stlouisfed.org/series/BSCICP03USM665S) | Normalised (long-term average = 100) | Monthly | _Limitations:_ OECD composite that may be discontinued or re-based; verify after first ingest. |


### Household financial health

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `consumer_credit_total` | Total Consumer Credit Outstanding | FRED [TOTALSL](https://fred.stlouisfed.org/series/TOTALSL) | Billions of Dollars | Monthly |  |
| `revolving_credit` | Revolving Consumer Credit (mostly credit cards) | FRED [REVOLSL](https://fred.stlouisfed.org/series/REVOLSL) | Billions of Dollars | Monthly |  |
| `auto_loans` | Motor Vehicle Loans Owned and Securitized | FRED [MVLOAS](https://fred.stlouisfed.org/series/MVLOAS) | Billions of Dollars | Quarterly |  |
| `household_mortgage_debt` | Households and Nonprofits - One-to-Four-Family Residential Mortgages (Liability) | FRED [HHMSDODNS](https://fred.stlouisfed.org/series/HHMSDODNS) | Billions of Dollars | Quarterly |  |
| `cc_delinquency` | Delinquency Rate on Credit Card Loans (commercial banks) | FRED [DRCCLACBS](https://fred.stlouisfed.org/series/DRCCLACBS) | Percent | Quarterly |  |
| `consumer_loan_delinquency` | Delinquency Rate on Consumer Loans (commercial banks) | FRED [DRCLACBS](https://fred.stlouisfed.org/series/DRCLACBS) | Percent | Quarterly |  |
| `mortgage_delinquency` | Delinquency Rate on Single-Family Residential Mortgages (commercial banks) | FRED [DRSFRMACBS](https://fred.stlouisfed.org/series/DRSFRMACBS) | Percent | Quarterly | _Limitations:_ Loans held by commercial banks only; excludes loans held by Fannie/Freddie securities and non-banks. |
| `savings_rate` | Personal Saving Rate | FRED [PSAVERT](https://fred.stlouisfed.org/series/PSAVERT) | Percent of disposable income | Monthly | Personal saving as a share of disposable personal income (BEA). _Limitations:_ Heavily revised in annual and comprehensive BEA updates. |
| `debt_service_ratio` | Household Debt Service Payments as % of Disposable Income | FRED [TDSP](https://fred.stlouisfed.org/series/TDSP) | Percent | Quarterly |  |
| `household_bankruptcies` | Household bankruptcy filings | — (planned: HUD User datasets) | Filings | Quarterly | **Unavailable.** Published by the U.S. Courts as statistical tables (no API). Planned as a file-based connector. |


## Dashboard: Personal Financial Decision Center

Decision-support tools that combine the other dashboards. Not personalized financial advice.


### Current conditions that matter for big decisions

| Key | Indicator | Source / series | Units | Freq. | Notes |
|---|---|---|---|---|---|
| `mortgage_30y` | 30-Year Fixed Mortgage Rate (Freddie Mac PMMS) | FRED [MORTGAGE30US](https://fred.stlouisfed.org/series/MORTGAGE30US) | Percent | Weekly | Average 30-year fixed rate on conforming conventional mortgages, from Freddie Mac's weekly survey. _Limitations:_ An average for prime borrowers with ~20% down; individual quotes vary with credit, points and loan size. |
| `mortgage_15y` | 15-Year Fixed Mortgage Rate (Freddie Mac PMMS) | FRED [MORTGAGE15US](https://fred.stlouisfed.org/series/MORTGAGE15US) | Percent | Weekly | Average 15-year fixed rate from Freddie Mac's weekly survey. |
| `sofr_30d` | 30-Day Average SOFR | FRED [SOFR30DAYAVG](https://fred.stlouisfed.org/series/SOFR30DAYAVG) | Percent | Daily | 30-day compounded average of the Secured Overnight Financing Rate, published by the New York Fed. _Limitations:_ Starts 2018. Today's value says nothing about where the index will be when an ARM resets. |
| `case_shiller_national` | S&P CoreLogic Case-Shiller U.S. National Home Price Index | FRED [CSUSHPINSA](https://fred.stlouisfed.org/series/CSUSHPINSA) | Index Jan 2000=100 | Monthly | Repeat-sales index of single-family home prices (not seasonally adjusted). _Limitations:_ Published with a ~2 month lag; not seasonally adjusted, so compare year-over-year. |
| `cpi_rent` | CPI - Rent of Primary Residence | Bureau of Labor Statistics Public Data API [CUSR0000SEHA](https://data.bls.gov/timeseries/CUSR0000SEHA) | Index 1982-1984=100 | Monthly | What tenants pay for rent, seasonally adjusted. Seasonally adjusted; loaded directly from BLS. |
| `fed_funds_effective` | Effective Federal Funds Rate | FRED [DFF](https://fred.stlouisfed.org/series/DFF) | Percent | Daily | Volume-weighted median rate on overnight unsecured loans between banks (the Fed's policy rate in practice). _Limitations:_ Since 2008 the Fed sets a target range; this rate trades inside it. |
| `ust_10y` | 10-Year Treasury Constant Maturity Yield | FRED [DGS10](https://fred.stlouisfed.org/series/DGS10) | Percent | Daily | Market yield on 10-year U.S. Treasury notes, constant maturity basis. _Limitations:_ Reflects inflation expectations, growth expectations and a term premium together; this series alone cannot separate them. |
| `tips_10y` | 10-Year TIPS Yield (real) | FRED [DFII10](https://fred.stlouisfed.org/series/DFII10) | Percent | Daily | Market yield on 10-year Treasury Inflation-Protected Securities, i.e. a real (inflation-adjusted) yield. _Limitations:_ Starts in 2003. TIPS liquidity is lower than nominal Treasuries. |
| `cpi` | Consumer Price Index for All Urban Consumers (CPI-U) | FRED [CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL) | Index 1982-1984=100 | Monthly | Average change in prices paid by urban consumers for a basket of goods and services (BLS), seasonally adjusted. _Limitations:_ The index level is shown as published; inflation rates (YoY %) are derived by this platform. Seasonally adjusted values are revised each February for five years. _ALFRED vintages stored._ |
| `deposit_rate_savings` | National Average Rate on Savings Accounts | FRED [SNDR](https://fred.stlouisfed.org/series/SNDR) | Percent | Monthly | FDIC national average interest rate paid on savings accounts. _Limitations:_ An average across all banks and balances, weighted toward large banks that pay little. Not a rate any one account offers. |
| `unemployment_rate` | Unemployment Rate | FRED [UNRATE](https://fred.stlouisfed.org/series/UNRATE) | Percent | Monthly | Share of the labor force without a job and actively looking (BLS household survey). _Limitations:_ Survey-based with a margin of error of roughly +/-0.2 percentage points month to month. Does not count discouraged workers. _ALFRED vintages stored._ |
| `unemployment_duration_median` | Median Duration of Unemployment | FRED [UEMPMED](https://fred.stlouisfed.org/series/UEMPMED) | Weeks | Monthly | Median number of weeks that currently unemployed people have been looking for work (BLS household survey). _Limitations:_ A median for everyone unemployed; individual job searches vary widely by field, region and seniority. |


### Calculators

_Widget: `decision_tools`._


## Supporting series (used by widgets)

| Key | Indicator | FRED series | Units | Freq. |
|---|---|---|---|---|
| `ust_1m` | 1-Month Treasury Constant Maturity Yield | [DGS1MO](https://fred.stlouisfed.org/series/DGS1MO) | Percent | Daily |
| `ust_6m` | 6-Month Treasury Constant Maturity Yield | [DGS6MO](https://fred.stlouisfed.org/series/DGS6MO) | Percent | Daily |
| `ust_1y` | 1-Year Treasury Constant Maturity Yield | [DGS1](https://fred.stlouisfed.org/series/DGS1) | Percent | Daily |
| `ust_3y` | 3-Year Treasury Constant Maturity Yield | [DGS3](https://fred.stlouisfed.org/series/DGS3) | Percent | Daily |
| `ust_7y` | 7-Year Treasury Constant Maturity Yield | [DGS7](https://fred.stlouisfed.org/series/DGS7) | Percent | Daily |
| `ust_20y` | 20-Year Treasury Constant Maturity Yield | [DGS20](https://fred.stlouisfed.org/series/DGS20) | Percent | Daily |

---
175 catalog entries; 164 available from integrated sources.
