"""
run_pipeline.py – runs the complete ETL process.

    python etl/run_pipeline.py            # normal (incremental) run
    python etl/run_pipeline.py --full     # reload everything from START_DATE

Flow:
  1. create tables (if missing)       -> sql/01_tables.sql
  2. decide from which date to load   -> incremental: last loaded hour minus 14 days
  3. EXTRACT  each series from SMARD
  4. TRANSFORM with pandas
  5. LOAD     into MySQL (upsert)
  6. refresh dimensions + views        -> sql/02_views.sql
  7. DATA QUALITY checks
  8. write a log entry into pipeline_runs
"""
import argparse
import logging
import sys
from datetime import datetime, timedelta

from config import LOG_DIR, REFRESH_OVERLAP_DAYS, SERIES, SQL_DIR, START_DATE
from data_quality import run_checks
from extract import extract_series
from load import (get_connection, get_max_timestamp, refresh_dim_date,
                  refresh_dim_series, run_sql_file, upsert_raw)
from transform import transform

LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(message)s",
    handlers=[logging.FileHandler(LOG_DIR / "pipeline.log", encoding="utf-8"),
              logging.StreamHandler(sys.stdout)],
)
logging.getLogger("mysql.connector").setLevel(logging.WARNING)
log = logging.getLogger("pipeline")


def main(full_reload: bool = False) -> None:
    conn = get_connection()
    cur = conn.cursor()

    run_sql_file(conn, SQL_DIR / "01_tables.sql")
    cur.execute("INSERT INTO pipeline_runs (started_at, status) VALUES (%s, 'running')",
                (datetime.now(),))
    run_id = cur.lastrowid
    conn.commit()

    try:
        # ---- 2. incremental window ----------------------------------------
        max_ts = get_max_timestamp(conn)
        if full_reload or max_ts is None:
            load_from = datetime.fromisoformat(START_DATE)
            log.info("Full load from %s", load_from.date())
        else:
            load_from = max_ts - timedelta(days=REFRESH_OVERLAP_DAYS)
            log.info("Incremental load from %s (latest in DB: %s)", load_from, max_ts)

        # ---- 3-5. extract, transform, load per series ----------------------
        total = 0
        for series_id, key, name_de, *_ in SERIES:
            rows = extract_series(series_id, load_from)
            df, stats = transform(rows)
            loaded = upsert_raw(conn, df)
            total += loaded
            log.info("%-15s raw=%6d  nulls=%5d  dupes=%d  loaded=%6d",
                     key, stats["rows_raw"], stats["rows_null_removed"],
                     stats["duplicates_removed"], loaded)

        # ---- 6. dimensions + views ----------------------------------------
        refresh_dim_series(conn)
        n_days = refresh_dim_date(conn)
        run_sql_file(conn, SQL_DIR / "02_views.sql")
        log.info("dim_date: %d days, views refreshed", n_days)

        # ---- 7. data quality -----------------------------------------------
        results = run_checks(conn, run_id)
        problems = [r for r in results if r[2] != "PASS"]
        log.info("Data quality: %d checks, %d PASS, %d WARN, %d FAIL",
                 len(results), sum(r[2] == "PASS" for r in results),
                 sum(r[2] == "WARN" for r in results), sum(r[2] == "FAIL" for r in results))
        for check, sid, status, detail in problems:
            log.warning("  %s  %-13s series %s: %s", status, check, sid, detail)

        # ---- 8. log run ----------------------------------------------------
        cur.execute("UPDATE pipeline_runs SET finished_at=%s, status='success', rows_loaded=%s, "
                    "message=%s WHERE run_id=%s",
                    (datetime.now(), total, f"{len(problems)} DQ warnings/failures", run_id))
        conn.commit()
        log.info("Pipeline finished: %d rows loaded", total)

    except Exception as exc:
        conn.rollback()
        cur.execute("UPDATE pipeline_runs SET finished_at=%s, status='failed', message=%s "
                    "WHERE run_id=%s", (datetime.now(), str(exc)[:500], run_id))
        conn.commit()
        log.exception("Pipeline failed")
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SMARD energy market ETL pipeline")
    parser.add_argument("--full", action="store_true", help="reload all data from START_DATE")
    main(full_reload=parser.parse_args().full)
