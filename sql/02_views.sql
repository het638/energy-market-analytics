-- =====================================================================
-- 02_views.sql  –  transformation layer (replaces dbt in this project)
--
--   raw_smard_hourly            (table, long format)
--        |
--        +--> fact_generation_hourly   one row per hour x energy source  -> dim_series, dim_date
--        +--> fact_market_hourly       one row per hour: price, load, generation mix
--                  |
--                  +--> v_monthly_kpis
--                  +--> v_negative_price_hours
--                  +--> v_price_profile_by_hour
--                  +--> v_daily_price_spread     (basis for the load-shifting scenario)
--        dq_results --> v_dq_latest
--
-- Re-created by the pipeline on every run (CREATE OR REPLACE).
-- =====================================================================


-- ---------------------------------------------------------------------
-- FACT 1: generation per hour and source (long) - for stacked charts by source
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW fact_generation_hourly AS
SELECT
    r.ts_utc,
    r.ts_local,
    CAST(DATE_FORMAT(r.ts_local, '%Y%m%d') AS UNSIGNED) AS date_key,
    HOUR(r.ts_local)                                   AS hour_of_day,
    r.series_id,
    r.value                                            AS generation_mwh
FROM raw_smard_hourly r
JOIN dim_series s ON s.series_id = r.series_id
WHERE s.series_type = 'generation';


-- ---------------------------------------------------------------------
-- FACT 2: market per hour (wide) - price, load and generation mix side by side
-- Only complete hours (all series available) are included.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW fact_market_hourly AS
SELECT
    p.*,
    p.solar_mwh + p.wind_onshore_mwh + p.wind_offshore_mwh + p.biomass_mwh
        + p.hydro_mwh + p.other_renew_mwh                              AS renewable_mwh,
    p.lignite_mwh + p.hard_coal_mwh + p.gas_mwh + p.nuclear_mwh
        + p.other_conv_mwh                                             AS conventional_mwh,
    p.load_mwh - p.solar_mwh - p.wind_onshore_mwh - p.wind_offshore_mwh AS residual_load_mwh,
    CASE WHEN p.price_eur_mwh < 0 THEN 1 ELSE 0 END                    AS is_negative_price
FROM (
    SELECT
        r.ts_utc,
        MAX(r.ts_local)                                                AS ts_local,
        CAST(DATE_FORMAT(MAX(r.ts_local), '%Y%m%d') AS UNSIGNED)       AS date_key,
        HOUR(MAX(r.ts_local))                                          AS hour_of_day,
        MAX(CASE WHEN r.series_id = 4169 THEN r.value END)             AS price_eur_mwh,
        MAX(CASE WHEN r.series_id = 410  THEN r.value END)             AS load_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 4068 THEN r.value END),0) AS solar_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 4067 THEN r.value END),0) AS wind_onshore_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 1225 THEN r.value END),0) AS wind_offshore_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 4066 THEN r.value END),0) AS biomass_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 1226 THEN r.value END),0) AS hydro_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 1228 THEN r.value END),0) AS other_renew_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 1223 THEN r.value END),0) AS lignite_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 4069 THEN r.value END),0) AS hard_coal_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 4071 THEN r.value END),0) AS gas_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 1224 THEN r.value END),0) AS nuclear_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 1227 THEN r.value END),0) AS other_conv_mwh,
        COALESCE(MAX(CASE WHEN r.series_id = 4070 THEN r.value END),0) AS pumped_storage_mwh
    FROM raw_smard_hourly r
    GROUP BY r.ts_utc
    -- complete hours only: all 13 active series present. Generation is published a few days
    -- later than prices. Nuclear (1224) is excluded because the series ends in 2024 (Atomausstieg).
    HAVING SUM(r.series_id <> 1224) = 13
) p;


-- ---------------------------------------------------------------------
-- ANALYSIS 1: monthly KPIs
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_monthly_kpis AS
SELECT
    d.year_month_label,
    d.year,
    d.month,
    COUNT(*)                                                    AS hours,
    ROUND(AVG(f.price_eur_mwh), 2)                              AS avg_price_eur_mwh,
    ROUND(MIN(f.price_eur_mwh), 2)                              AS min_price_eur_mwh,
    ROUND(MAX(f.price_eur_mwh), 2)                              AS max_price_eur_mwh,
    ROUND(STDDEV_POP(f.price_eur_mwh), 2)                       AS price_volatility,
    SUM(f.is_negative_price)                                    AS negative_price_hours,
    ROUND(SUM(f.load_mwh) / 1e6, 2)                             AS load_twh,
    ROUND(SUM(f.renewable_mwh) / SUM(f.renewable_mwh + f.conventional_mwh) * 100, 1)
                                                                AS renewable_share_pct,
    ROUND(SUM(f.solar_mwh) / SUM(f.renewable_mwh + f.conventional_mwh) * 100, 1)
                                                                AS solar_share_pct,
    ROUND(SUM(f.wind_onshore_mwh + f.wind_offshore_mwh)
          / SUM(f.renewable_mwh + f.conventional_mwh) * 100, 1) AS wind_share_pct
FROM fact_market_hourly f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.year_month_label, d.year, d.month;


-- ---------------------------------------------------------------------
-- ANALYSIS 2: every hour with a negative price - what was happening?
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_negative_price_hours AS
SELECT
    f.ts_local,
    f.date_key,
    f.hour_of_day,
    d.weekday_name_de,
    d.is_workday,
    d.holiday_name,
    d.season_de,
    f.price_eur_mwh,
    f.load_mwh,
    ROUND(f.solar_mwh / f.load_mwh * 100, 1)                              AS solar_pct_of_load,
    ROUND((f.wind_onshore_mwh + f.wind_offshore_mwh) / f.load_mwh * 100, 1) AS wind_pct_of_load,
    ROUND(f.renewable_mwh / f.load_mwh * 100, 1)                          AS renewable_pct_of_load,
    CASE
        WHEN f.solar_mwh >= f.wind_onshore_mwh + f.wind_offshore_mwh THEN 'Solar'
        ELSE 'Wind'
    END                                                                   AS main_driver
FROM fact_market_hourly f
JOIN dim_date d ON d.date_key = f.date_key
WHERE f.price_eur_mwh < 0;


-- ---------------------------------------------------------------------
-- ANALYSIS 3: average price per hour of the day (daily price curve)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_price_profile_by_hour AS
SELECT
    d.year,
    d.season_de,
    d.is_workday,
    f.hour_of_day,
    COUNT(*)                         AS hours,
    ROUND(AVG(f.price_eur_mwh), 2)   AS avg_price_eur_mwh,
    ROUND(AVG(f.solar_mwh), 0)       AS avg_solar_mwh,
    ROUND(AVG(f.wind_onshore_mwh + f.wind_offshore_mwh), 0) AS avg_wind_mwh,
    ROUND(AVG(f.load_mwh), 0)        AS avg_load_mwh,
    SUM(f.is_negative_price)         AS negative_price_hours
FROM fact_market_hourly f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.year, d.season_de, d.is_workday, f.hour_of_day;


-- ---------------------------------------------------------------------
-- ANALYSIS 4: daily price spread = savings potential of load shifting
-- For each day: average of the 6 cheapest vs. the 6 most expensive hours.
-- A company that moves 1 MWh from an expensive to a cheap hour saves
-- (avg_expensive6 - avg_cheapest6) EUR. Power BI multiplies this with a what-if volume.
-- 6 of 24 hours means a flat load can shift up to 25 percent of its daily volume.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_daily_price_spread AS
WITH ranked AS (
    SELECT
        f.date_key,
        f.price_eur_mwh,
        ROW_NUMBER() OVER (PARTITION BY f.date_key ORDER BY f.price_eur_mwh ASC)  AS rank_cheap,
        ROW_NUMBER() OVER (PARTITION BY f.date_key ORDER BY f.price_eur_mwh DESC) AS rank_expensive,
        COUNT(*)     OVER (PARTITION BY f.date_key)                               AS hours_in_day
    FROM fact_market_hourly f
)
SELECT
    date_key,
    MAX(hours_in_day)                                                     AS hours_in_day,
    ROUND(AVG(price_eur_mwh), 2)                                          AS avg_price_eur_mwh,
    ROUND(AVG(CASE WHEN rank_cheap     <= 6 THEN price_eur_mwh END), 2)   AS avg_cheapest6_eur_mwh,
    ROUND(AVG(CASE WHEN rank_expensive <= 6 THEN price_eur_mwh END), 2)   AS avg_expensive6_eur_mwh,
    ROUND(AVG(CASE WHEN rank_expensive <= 6 THEN price_eur_mwh END)
        - AVG(CASE WHEN rank_cheap     <= 6 THEN price_eur_mwh END), 2)   AS spread_eur_mwh
FROM ranked
GROUP BY date_key
HAVING MAX(hours_in_day) >= 23;


-- ---------------------------------------------------------------------
-- MONITORING: result of the most recent data quality run
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_dq_latest AS
SELECT
    q.checked_at,
    q.check_name,
    q.series_id,
    s.name_de AS series_name,
    q.status,
    q.detail
FROM dq_results q
LEFT JOIN dim_series s ON s.series_id = q.series_id
WHERE q.run_id = (SELECT MAX(run_id) FROM dq_results);
