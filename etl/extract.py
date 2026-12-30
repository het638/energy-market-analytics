"""
extract.py – download hourly data from the SMARD API.

SMARD stores data in weekly "chunks". For each series we:
  1. read the index file -> list of week start timestamps (milliseconds)
  2. keep only the weeks we need (incremental load)
  3. download each week and collect (series_id, timestamp_ms, value)
"""
import time
from datetime import datetime, timezone

import requests

from config import REGION, RESOLUTION, SMARD_BASE_URL

WEEK_MS = 7 * 24 * 3600 * 1000

session = requests.Session()   # re-uses the connection -> faster


def _get_json(url: str, retries: int = 3) -> dict:
    """GET a URL and return JSON. Retries on network errors with a short pause."""
    for attempt in range(1, retries + 1):
        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == retries:
                raise
            time.sleep(2 * attempt)


def get_week_timestamps(series_id: int) -> list[int]:
    url = f"{SMARD_BASE_URL}/{series_id}/{REGION}/index_{RESOLUTION}.json"
    return _get_json(url)["timestamps"]


def get_week_data(series_id: int, week_ts: int) -> list[list]:
    url = (f"{SMARD_BASE_URL}/{series_id}/{REGION}/"
           f"{series_id}_{REGION}_{RESOLUTION}_{week_ts}.json")
    return _get_json(url)["series"]          # [[timestamp_ms, value_or_null], ...]


def extract_series(series_id: int, load_from: datetime) -> list[tuple]:
    """Return all (series_id, ts_ms, value) rows from `load_from` (UTC) until today."""
    load_from_ms = int(load_from.replace(tzinfo=timezone.utc).timestamp() * 1000)

    # a week chunk is needed if it ENDS after load_from
    weeks = [ts for ts in get_week_timestamps(series_id) if ts + WEEK_MS > load_from_ms]

    rows = []
    for week_ts in weeks:
        for ts_ms, value in get_week_data(series_id, week_ts):
            if ts_ms >= load_from_ms:
                rows.append((series_id, ts_ms, value))
        time.sleep(0.05)                     # be polite to the public API
    return rows
