"""
config.py – central settings for the pipeline.

* Which SMARD series we download (SERIES)
* From which date (START_DATE)
* Database connection (read from the .env file, never hard-coded)
"""
import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_DIR / "sql"
LOG_DIR = PROJECT_DIR / "logs"

# ---------------------------------------------------------------------------
# SMARD (Bundesnetzagentur) – free, no API key needed
# URL pattern: {BASE}/{id}/{region}/index_hour.json  -> list of weekly timestamps
#              {BASE}/{id}/{region}/{id}_{region}_hour_{ts}.json -> hourly values
# ---------------------------------------------------------------------------
SMARD_BASE_URL = "https://www.smard.de/app/chart_data"
REGION = "DE"
RESOLUTION = "hour"

START_DATE = "2023-01-01"      # first day we load on an empty database
REFRESH_OVERLAP_DAYS = 14      # re-download the last 2 weeks (SMARD revises recent values)

# (series_id, key, German name, English name, type, category, unit, sort order)
SERIES = [
    (4169, "price",          "Großhandelspreis (Day-Ahead)", "Day-ahead price",      "price",       None,            "EUR/MWh", 1),
    (410,  "load",           "Stromverbrauch (Netzlast)",    "Electricity load",     "consumption", None,            "MWh",     2),
    (4068, "solar",          "Photovoltaik",                 "Solar",                "generation",  "Erneuerbar",    "MWh",     10),
    (4067, "wind_onshore",   "Wind an Land",                 "Wind onshore",         "generation",  "Erneuerbar",    "MWh",     11),
    (1225, "wind_offshore",  "Wind auf See",                 "Wind offshore",        "generation",  "Erneuerbar",    "MWh",     12),
    (4066, "biomass",        "Biomasse",                     "Biomass",              "generation",  "Erneuerbar",    "MWh",     13),
    (1226, "hydro",          "Wasserkraft",                  "Hydro",                "generation",  "Erneuerbar",    "MWh",     14),
    (1228, "other_renew",    "Sonstige Erneuerbare",         "Other renewables",     "generation",  "Erneuerbar",    "MWh",     15),
    (1223, "lignite",        "Braunkohle",                   "Lignite",              "generation",  "Konventionell", "MWh",     20),
    (4069, "hard_coal",      "Steinkohle",                   "Hard coal",            "generation",  "Konventionell", "MWh",     21),
    (4071, "gas",            "Erdgas",                       "Natural gas",          "generation",  "Konventionell", "MWh",     22),
    (1224, "nuclear",        "Kernenergie",                  "Nuclear",              "generation",  "Konventionell", "MWh",     23),
    (1227, "other_conv",     "Sonstige Konventionelle",      "Other conventional",   "generation",  "Konventionell", "MWh",     24),
    (4070, "pumped_storage", "Pumpspeicher",                 "Pumped storage",       "generation",  "Speicher",      "MWh",     30),
]
SERIES_IDS = [s[0] for s in SERIES]

# 6 groups for charts (max. 6-8 colours stay distinguishable). Order = stacking order,
# chosen so neighbouring colours pass the colour-blindness check.
SOURCE_GROUPS = {
    4067: ("Wind", 1), 1225: ("Wind", 1),
    4068: ("Solar", 2),
    4066: ("Biomasse & Wasser", 3), 1226: ("Biomasse & Wasser", 3), 1228: ("Biomasse & Wasser", 3),
    1224: ("Sonstige", 4), 1227: ("Sonstige", 4), 4070: ("Sonstige", 4),
    1223: ("Kohle", 5), 4069: ("Kohle", 5),
    4071: ("Erdgas", 6),
}

# series that no longer receive new data -> skipped in the freshness check
DISCONTINUED = {1224: "Atomausstieg 15.04.2023 - SMARD series ended"}
PRICE_SERIES_ID = 4169


def load_env_file(path: Path = PROJECT_DIR / ".env") -> None:
    """Read KEY=VALUE lines from .env into os.environ (tiny replacement for python-dotenv)."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Copy .env.example to .env and fill in your MySQL password."
        )
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def db_settings() -> dict:
    load_env_file()
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": int(os.environ.get("DB_PORT", 3306)),
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
        "database": os.environ.get("DB_NAME", "energy_market"),
    }
