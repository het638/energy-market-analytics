-- =====================================================================
-- 01_tables.sql  –  physical tables
-- Layer 1 (raw):        raw_smard_hourly   -> data exactly as delivered by SMARD
-- Layer 2 (dimensions): dim_series, dim_date
-- Monitoring:           pipeline_runs, dq_results
-- The Python pipeline runs this file automatically (IF NOT EXISTS = safe to re-run).
-- =====================================================================

-- One row per (series, hour). Long format = easy to add new series later.
CREATE TABLE IF NOT EXISTS raw_smard_hourly (
    series_id   SMALLINT       NOT NULL,           -- SMARD filter id (e.g. 4169 = price)
    ts_utc      DATETIME       NOT NULL,           -- start of the hour, UTC
    ts_local    DATETIME       NOT NULL,           -- same hour in Europe/Berlin time
    value       DECIMAL(12,3)  NOT NULL,           -- EUR/MWh for price, MWh for volumes
    loaded_at   TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP
                               ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (series_id, ts_utc),               -- prevents duplicates
    KEY idx_ts_utc (ts_utc)
);

-- Describes every series: name, type and category (renewable / conventional ...)
CREATE TABLE IF NOT EXISTS dim_series (
    series_id    SMALLINT     NOT NULL PRIMARY KEY,
    series_key   VARCHAR(40)  NOT NULL,            -- short technical name, e.g. 'solar'
    name_de      VARCHAR(60)  NOT NULL,
    name_en      VARCHAR(60)  NOT NULL,
    series_type  VARCHAR(20)  NOT NULL,            -- price | consumption | generation
    category     VARCHAR(20)  NULL,                -- Erneuerbar | Konventionell | Speicher
    unit         VARCHAR(10)  NOT NULL,
    sort_order   TINYINT      NOT NULL,
    group_de     VARCHAR(30)  NULL,               -- Wind | Solar | Biomasse & Wasser | Sonstige | Kohle | Erdgas
    group_sort   TINYINT      NULL
);

-- Calendar table (one row per day) incl. German public holidays
CREATE TABLE IF NOT EXISTS dim_date (
    date_key        INT          NOT NULL PRIMARY KEY,   -- yyyymmdd
    full_date       DATE         NOT NULL,
    year            SMALLINT     NOT NULL,
    quarter         TINYINT      NOT NULL,
    month           TINYINT      NOT NULL,
    month_name_de   VARCHAR(12)  NOT NULL,
    year_month_label CHAR(7)      NOT NULL,               -- '2025-03'
    iso_week        TINYINT      NOT NULL,
    weekday_num     TINYINT      NOT NULL,               -- 1 = Monday ... 7 = Sunday
    weekday_name_de VARCHAR(12)  NOT NULL,
    is_weekend      TINYINT(1)   NOT NULL,
    is_holiday      TINYINT(1)   NOT NULL,               -- nationwide German holiday
    holiday_name    VARCHAR(40)  NULL,
    is_workday      TINYINT(1)   NOT NULL,
    season_de       VARCHAR(10)  NOT NULL,               -- Winter | Frühling | Sommer | Herbst
    month_start     DATE         NOT NULL                -- first day of the month (time axis in Power BI)
);

-- One row per pipeline execution (audit log)
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id        INT AUTO_INCREMENT PRIMARY KEY,
    started_at    DATETIME     NOT NULL,
    finished_at   DATETIME     NULL,
    status        VARCHAR(10)  NOT NULL,                 -- running | success | failed
    rows_loaded   INT          NULL,
    message       VARCHAR(500) NULL
);

-- Results of the automated data quality checks
CREATE TABLE IF NOT EXISTS dq_results (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    run_id       INT          NOT NULL,
    checked_at   DATETIME     NOT NULL,
    check_name   VARCHAR(40)  NOT NULL,
    series_id    SMALLINT     NULL,
    status       VARCHAR(5)   NOT NULL,                  -- PASS | WARN | FAIL
    detail       VARCHAR(300) NULL
);
