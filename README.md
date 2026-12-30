# Energiemarkt-Analytics Deutschland ⚡

**End-to-end BI project on the German electricity market.** An automated Python ETL pipeline loads
hourly data from the Bundesnetzagentur (SMARD) into MySQL, models it as a star schema with SQL views,
checks data quality automatically and visualises the results in an interactive Power BI dashboard.

> **Business question:** When is electricity cheap or even negative in Germany, what drives it –
> and how much could a company save by shifting part of its consumption into cheap hours?

![Übersicht](docs/screenshots/01_uebersicht.png)

---

## Key findings (2023 – Dec 2026, ~35,000 hours)

| | Finding |
|---|---|
| 📈 | **Negative prices are becoming normal:** 300 hours (2023) → 457 (2024) → 573 (2025) |
| ☀️ | **71 % of negative hours are driven by solar**, 82 % fall between 10 and 16 h, 66 % on weekends or public holidays |
| 🕑 | In summer, electricity at **14:00 costs on average 6.7 €/MWh – at 20:00 it costs 134.5 €/MWh** (factor 20) |
| 🌱 | Renewables supplied **57 % (2023) → 60 % (2026)** of generation; solar alone 12.5 % → 18.7 % |
| 🏭 | **Load shifting:** moving 20 % of a company's daily consumption from the 6 most expensive into the 6 cheapest hours cuts energy purchasing costs by **18 – 20 %** (day-ahead price, excl. grid fees and taxes) |

## Architecture

```
SMARD API (Bundesnetzagentur)  –  14 hourly series: day-ahead price, load, 12 generation sources
        │
        ▼
Python ETL  (etl/run_pipeline.py)
  extract.py       download weekly JSON chunks · incremental (last 14 days) · retry
  transform.py     pandas: remove nulls · UTC → Europe/Berlin · de-duplicate
  load.py          MySQL upsert (idempotent) · calendar table with German public holidays
  data_quality.py  56 automated checks → table dq_results
        │
        ▼
MySQL  energy_market
  raw_smard_hourly ─┬─► fact_market_hourly ──► analysis views (monthly KPIs, negative prices,
                    │                           daily price profile, load-shifting spread)
                    └─► fact_generation_hourly
  dim_series · dim_date · pipeline_runs · dq_results
        │  ODBC
        ▼
Power BI  (powerbi/Energiemarkt.pbip – 6 pages, 34 DAX measures, what-if parameters)
```

**Automation:** `run_pipeline.bat` runs daily via Windows Task Scheduler. Every run is logged in
`logs/pipeline.log` and in the table `pipeline_runs`.

## Dashboard

| Page | Content | Interaction |
|---|---|---|
| **Übersicht** | KPIs, monthly price, renewable share, negative hours | KPI cards compare the selected year with the previous year (▲/▼, coloured) |
| **Erzeugungsmix** | Generation by energy source, renewable vs. conventional | Click a segment to cross-filter, drill down from group to source (e.g. Wind → onshore/offshore) |
| **Negative Preise** | When and why prices turn negative (solar vs. wind) | Table of all negative hours, filtered by every chart |
| **Tagesprofil** | Average price and generation per hour of the day | Season slicer, one line per season |
| **Lastverschiebung** | Scenario: savings from shifting consumption | What-if parameters for daily consumption and shifted share – all values recalculate live |
| **Datenqualität** | Result of the last pipeline run's checks | PASS / WARN / FAIL with status colours |

Navigation sidebar on every page, year buttons synced across all pages, tooltips with additional KPIs.

| | |
|---|---|
| ![Erzeugungsmix](docs/screenshots/02_erzeugungsmix.png) | ![Negative Preise](docs/screenshots/03_negative_preise.png) |
| ![Tagesprofil](docs/screenshots/04_tagesprofil.png) | ![Lastverschiebung](docs/screenshots/05_lastverschiebung.png) |

## Data model (star schema)

| Table / view | Grain | Purpose |
|---|---|---|
| `fact_market_hourly` | 1 row per hour | price, load, generation mix, renewable & residual load |
| `fact_generation_hourly` | hour × energy source | generation by source |
| `dim_series` | energy source | names DE/EN, category, group (Wind, Solar, Kohle, …) |
| `dim_date` | day | calendar, season, German public holidays, workday flag |
| `v_monthly_kpis` | month | avg price, volatility, negative hours, renewable share |
| `v_negative_price_hours` | hour | all negative-price hours + main driver (solar / wind) |
| `v_price_profile_by_hour` | year × season × hour | daily price curve |
| `v_daily_price_spread` | day | 6 cheapest vs. 6 most expensive hours → load-shifting potential |
| `v_dq_latest` | check | latest data quality results |

## Data quality checks

| Check | Rule |
|---|---|
| coverage | every configured series has data |
| completeness | no missing hours between first and last timestamp |
| freshness | latest data not older than 5 days (WARN) / 10 days (FAIL); discontinued series (nuclear, phase-out April 2023) are flagged, not failed |
| non_negative | generation and load ≥ 0 |
| price_range | price within EU market limits (−500 … +4,000 €/MWh) |

## Load-shifting method

For every day: average price of the 6 most expensive hours minus the 6 cheapest hours = **spread**.
A flat consumer that shifts *x* MWh per day saves *x* × spread. With 6 of 24 hours, up to 25 % of a flat
daily load can be shifted. Grid fees, taxes and levies are excluded – the saving refers to the energy price.

## Run it yourself

```bash
# 1. MySQL (once, as root): run sql/00_setup_database.sql (set a password first)
copy .env.example .env               # enter the same password
pip install -r requirements.txt

# 2. Load data (first run: 2023 → today, ~6 minutes; later runs: last 14 days)
python etl/run_pipeline.py

# 3. Key numbers for the README
python tools/key_findings.py

# 4. Dashboard: open powerbi/Energiemarkt.pbip in Power BI Desktop
#    (contains a data snapshot; to refresh, log in with the MySQL user via ODBC –
#     requires "MySQL ODBC 9.x Unicode Driver")
```

The Power BI project is generated from code (`tools/build_powerbi.py`): data model, DAX measures,
layout, colours and background are version-controlled as text. The colour palette was checked for
colour-blind safety.

## Tech stack

Python (pandas, requests) · MySQL 9 · SQL (views, window functions, CTEs) · Power BI (DAX, Power Query,
what-if parameters, PBIP) · Windows Task Scheduler · Git

## Data source

SMARD.de – Strommarktdaten der Bundesnetzagentur, licence CC BY 4.0.
Prices: day-ahead auction, bidding zone DE-LU.
