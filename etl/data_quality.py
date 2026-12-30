"""
data_quality.py – automated checks after every load.

Each check writes PASS / WARN / FAIL into the table dq_results,
so data quality can also be shown in Power BI.

Checks:
  1. coverage      – every configured series has data
  2. completeness  – no missing hours between first and last timestamp
  3. freshness     – data is up to date
  4. non_negative  – generation and load are never negative
  5. price_range   – prices within the EU market limits (-500 ... +4000 EUR/MWh)
"""
from datetime import datetime

from config import DISCONTINUED, PRICE_SERIES_ID, SERIES_IDS


def run_checks(conn, run_id: int) -> list[tuple]:
    cur = conn.cursor()
    now = datetime.now()
    results = []   # (check_name, series_id, status, detail)

    # --- 1 + 2 + 3: per series -------------------------------------------------
    cur.execute("""
        SELECT series_id,
               COUNT(*)                                        AS n_rows,
               MIN(ts_utc), MAX(ts_utc),
               TIMESTAMPDIFF(HOUR, MIN(ts_utc), MAX(ts_utc)) + 1 AS expected,
               TIMESTAMPDIFF(HOUR, MAX(ts_utc), UTC_TIMESTAMP()) AS hours_old
        FROM raw_smard_hourly
        GROUP BY series_id
    """)
    stats = {row[0]: row for row in cur.fetchall()}

    for sid in SERIES_IDS:
        if sid not in stats:
            results.append(("coverage", sid, "FAIL", "no data loaded"))
            continue
        _, n_rows, first, last, expected, hours_old = stats[sid]
        results.append(("coverage", sid, "PASS", f"{n_rows} rows {first:%Y-%m-%d} .. {last:%Y-%m-%d}"))

        missing = expected - n_rows
        pct = n_rows / expected * 100
        status = "PASS" if missing == 0 else ("WARN" if pct >= 99 else "FAIL")
        results.append(("completeness", sid, status, f"{missing} missing hours ({pct:.2f}% complete)"))

        # day-ahead prices lie in the future (hours_old < 0); generation data
        # is published by SMARD with a delay of a few days
        if sid in DISCONTINUED:
            results.append(("freshness", sid, "PASS",
                            f"discontinued ({DISCONTINUED[sid]}), last hour {last:%Y-%m-%d}"))
            continue
        status = "PASS" if hours_old <= 5 * 24 else ("WARN" if hours_old <= 10 * 24 else "FAIL")
        results.append(("freshness", sid, status, f"latest hour {last:%Y-%m-%d %H:%M} UTC"))

    # --- 4: no negative volumes -----------------------------------------------
    cur.execute("""
        SELECT series_id, COUNT(*) FROM raw_smard_hourly
        WHERE series_id <> %s AND value < 0
        GROUP BY series_id
    """, (PRICE_SERIES_ID,))
    negatives = dict(cur.fetchall())
    for sid in SERIES_IDS:
        if sid == PRICE_SERIES_ID:
            continue
        n = negatives.get(sid, 0)
        results.append(("non_negative", sid, "PASS" if n == 0 else "FAIL", f"{n} negative values"))

    # --- 5: price plausibility -------------------------------------------------
    cur.execute("""
        SELECT SUM(value < -500 OR value > 4000), MIN(value), MAX(value)
        FROM raw_smard_hourly WHERE series_id = %s
    """, (PRICE_SERIES_ID,))
    out_of_range, pmin, pmax = cur.fetchone()
    out_of_range = int(out_of_range or 0)
    results.append(("price_range", PRICE_SERIES_ID, "PASS" if out_of_range == 0 else "FAIL",
                    f"min {pmin} / max {pmax} EUR/MWh, {out_of_range} out of range"))

    # --- save --------------------------------------------------------------
    cur.executemany(
        "INSERT INTO dq_results (run_id, checked_at, check_name, series_id, status, detail) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        [(run_id, now, *r) for r in results],
    )
    conn.commit()
    cur.close()
    return results
