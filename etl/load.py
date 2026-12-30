"""
load.py – everything that writes to MySQL.

* run_sql_file()      : execute a .sql file (create tables / views)
* upsert_raw()        : insert new rows, update existing ones (no duplicates)
* refresh_dim_series(): fill the series dimension from config.SERIES
* refresh_dim_date()  : build the calendar table incl. German public holidays
"""
from datetime import date, datetime, timedelta
from pathlib import Path

import mysql.connector
import pandas as pd

from config import SERIES, SOURCE_GROUPS, START_DATE, db_settings


def get_connection():
    return mysql.connector.connect(**db_settings(), autocommit=False)


def run_sql_file(conn, path: Path) -> None:
    """Execute all statements of a .sql file (statements separated by ';')."""
    sql_text = path.read_text(encoding="utf-8")
    # remove full-line comments, then split into statements
    lines = [l for l in sql_text.splitlines() if not l.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    cur = conn.cursor()
    for stmt in statements:
        cur.execute(stmt)
    conn.commit()
    cur.close()


def get_max_timestamp(conn) -> datetime | None:
    """Latest hour already in the database (None if the table is empty)."""
    cur = conn.cursor()
    cur.execute("SELECT MAX(ts_utc) FROM raw_smard_hourly")
    result = cur.fetchone()[0]
    cur.close()
    return result


def upsert_raw(conn, df: pd.DataFrame, batch_size: int = 5000) -> int:
    """
    Insert rows in batches. If (series_id, ts_utc) already exists, the value is
    updated instead (= 'upsert'). Running the pipeline twice never creates duplicates.
    """
    if df.empty:
        return 0
    cur = conn.cursor()
    records = list(df[["series_id", "ts_utc", "ts_local", "value"]]
                   .itertuples(index=False, name=None))
    for start in range(0, len(records), batch_size):
        batch = records[start:start + batch_size]
        placeholders = ",".join(["(%s,%s,%s,%s)"] * len(batch))
        sql = (f"INSERT INTO raw_smard_hourly (series_id, ts_utc, ts_local, value) "
               f"VALUES {placeholders} AS new "
               f"ON DUPLICATE KEY UPDATE value = new.value, ts_local = new.ts_local")
        flat = [v for row in batch for v in row]
        flat = [v.to_pydatetime() if isinstance(v, pd.Timestamp) else v for v in flat]
        cur.execute(sql, flat)
    conn.commit()
    cur.close()
    return len(records)


def refresh_dim_series(conn) -> None:
    cur = conn.cursor()
    cur.execute("DELETE FROM dim_series")
    rows = [(*s, *SOURCE_GROUPS.get(s[0], (None, None))) for s in SERIES]
    cur.executemany(
        "INSERT INTO dim_series (series_id, series_key, name_de, name_en, series_type, "
        "category, unit, sort_order, group_de, group_sort) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        rows,
    )
    conn.commit()
    cur.close()


# ---------------------------------------------------------------------------
# Calendar dimension
# ---------------------------------------------------------------------------
MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
             "August", "September", "Oktober", "November", "Dezember"]
WEEKDAYS_DE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag",
               "Samstag", "Sonntag"]


def easter_sunday(year: int) -> date:
    """Gregorian Easter date (Anonymous Gregorian algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def german_holidays(year: int) -> dict[date, str]:
    """Nationwide public holidays in Germany (state-specific ones are not included)."""
    easter = easter_sunday(year)
    return {
        date(year, 1, 1): "Neujahr",
        easter - timedelta(days=2): "Karfreitag",
        easter + timedelta(days=1): "Ostermontag",
        date(year, 5, 1): "Tag der Arbeit",
        easter + timedelta(days=39): "Christi Himmelfahrt",
        easter + timedelta(days=50): "Pfingstmontag",
        date(year, 10, 3): "Tag der Deutschen Einheit",
        date(year, 12, 25): "1. Weihnachtstag",
        date(year, 12, 26): "2. Weihnachtstag",
    }


def season_de(month: int) -> str:
    return {12: "Winter", 1: "Winter", 2: "Winter",
            3: "Frühling", 4: "Frühling", 5: "Frühling",
            6: "Sommer", 7: "Sommer", 8: "Sommer"}.get(month, "Herbst")


def refresh_dim_date(conn) -> int:
    start = date.fromisoformat(START_DATE)
    end = date(date.today().year, 12, 31)
    holidays = {}
    for y in range(start.year, end.year + 1):
        holidays.update(german_holidays(y))

    rows = []
    d = start
    while d <= end:
        weekday = d.isoweekday()
        is_weekend = weekday >= 6
        holiday = holidays.get(d)
        rows.append((
            int(d.strftime("%Y%m%d")), d, d.year, (d.month - 1) // 3 + 1, d.month,
            MONTHS_DE[d.month - 1], d.strftime("%Y-%m"), d.isocalendar().week,
            weekday, WEEKDAYS_DE[weekday - 1], int(is_weekend), int(holiday is not None),
            holiday, int(not is_weekend and holiday is None), season_de(d.month),
            d.replace(day=1),
        ))
        d += timedelta(days=1)

    cur = conn.cursor()
    cur.execute("DELETE FROM dim_date")
    cur.executemany(
        "INSERT INTO dim_date (date_key, full_date, year, quarter, month, month_name_de, "
        "year_month_label, iso_week, weekday_num, weekday_name_de, is_weekend, is_holiday, "
        "holiday_name, is_workday, season_de, month_start) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
    conn.commit()
    cur.close()
    return len(rows)
