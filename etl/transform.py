"""
transform.py – clean the raw API rows with pandas.

Steps:
  * drop empty values (SMARD returns null for hours not yet published)
  * convert millisecond timestamps to UTC and to German local time
  * remove duplicates
  * basic type checks
"""
import pandas as pd


def transform(rows: list[tuple]) -> tuple[pd.DataFrame, dict]:
    df = pd.DataFrame(rows, columns=["series_id", "ts_ms", "value"])
    stats = {"rows_raw": len(df)}

    # 1) null values = hours that are not published yet -> remove
    df = df.dropna(subset=["value"])
    stats["rows_null_removed"] = stats["rows_raw"] - len(df)

    # 2) timestamps: ms since 1970 (UTC) -> datetime UTC + Europe/Berlin
    ts = pd.to_datetime(df["ts_ms"], unit="ms", utc=True)
    df["ts_utc"] = ts.dt.tz_localize(None)
    df["ts_local"] = ts.dt.tz_convert("Europe/Berlin").dt.tz_localize(None)

    # 3) duplicates (same series + same hour) -> keep the latest
    before = len(df)
    df = df.drop_duplicates(subset=["series_id", "ts_utc"], keep="last")
    stats["duplicates_removed"] = before - len(df)

    # 4) types
    df["series_id"] = df["series_id"].astype(int)
    df["value"] = df["value"].astype(float).round(3)

    df = df[["series_id", "ts_utc", "ts_local", "value"]].sort_values(["series_id", "ts_utc"])
    stats["rows_clean"] = len(df)
    return df, stats
