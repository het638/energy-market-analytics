"""
key_findings.py – prints the headline numbers used in the README and the CV.

    python tools/key_findings.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "etl"))
from load import get_connection  # noqa: E402

QUERIES = {
    "Yearly overview": """
        SELECT d.year,
               ROUND(AVG(f.price_eur_mwh), 1)                       AS avg_price,
               SUM(f.is_negative_price)                             AS neg_hours,
               ROUND(SUM(f.renewable_mwh) / SUM(f.renewable_mwh + f.conventional_mwh) * 100, 1) AS renew_pct,
               ROUND(SUM(f.solar_mwh) / SUM(f.renewable_mwh + f.conventional_mwh) * 100, 1)     AS solar_pct,
               ROUND(SUM(f.load_mwh) / 1e6, 1)                       AS load_twh,
               MIN(f.price_eur_mwh) AS min_price, MAX(f.price_eur_mwh) AS max_price
        FROM fact_market_hourly f JOIN dim_date d ON d.date_key = f.date_key
        GROUP BY d.year ORDER BY d.year""",
    "Negative hours: main driver": """
        SELECT main_driver, COUNT(*) AS hours,
               ROUND(COUNT(*) / (SELECT COUNT(*) FROM v_negative_price_hours) * 100, 1) AS pct
        FROM v_negative_price_hours GROUP BY main_driver""",
    "Negative hours: share at 10-16 h and on weekends/holidays": """
        SELECT ROUND(AVG(hour_of_day BETWEEN 10 AND 16) * 100, 1) AS pct_midday,
               ROUND(AVG(is_workday = 0) * 100, 1)               AS pct_non_workday
        FROM v_negative_price_hours""",
    "Cheapest / most expensive hour of the day (summer vs winter, last full year)": """
        SELECT season_de, hour_of_day, avg_price_eur_mwh
        FROM (SELECT season_de, hour_of_day, ROUND(AVG(avg_price_eur_mwh), 1) AS avg_price_eur_mwh,
                     RANK() OVER (PARTITION BY season_de ORDER BY AVG(avg_price_eur_mwh))      AS r_low,
                     RANK() OVER (PARTITION BY season_de ORDER BY AVG(avg_price_eur_mwh) DESC) AS r_high
              FROM v_price_profile_by_hour
              WHERE year = YEAR(CURDATE()) - 1 AND season_de IN ('Sommer', 'Winter')
              GROUP BY season_de, hour_of_day) x
        WHERE r_low = 1 OR r_high = 1 ORDER BY season_de, avg_price_eur_mwh""",
    "Load shifting: 100 MWh/day, 20 % shifted (per year)": """
        SELECT LEFT(date_key, 4) AS year,
               ROUND(AVG(spread_eur_mwh), 1)                                AS avg_spread,
               ROUND(SUM(avg_price_eur_mwh * 100))                          AS cost_eur,
               ROUND(SUM(spread_eur_mwh * 100 * 0.2))                       AS saving_eur,
               ROUND(SUM(spread_eur_mwh * 100 * 0.2) / SUM(avg_price_eur_mwh * 100) * 100, 1) AS saving_pct
        FROM v_daily_price_spread GROUP BY LEFT(date_key, 4) ORDER BY year""",
    "Data volume": """
        SELECT (SELECT COUNT(*) FROM raw_smard_hourly)   AS raw_rows,
               (SELECT COUNT(*) FROM fact_market_hourly) AS complete_hours,
               (SELECT MIN(ts_local) FROM fact_market_hourly) AS first_hour,
               (SELECT MAX(ts_local) FROM fact_market_hourly) AS last_hour""",
}


def main() -> None:
    conn = get_connection()
    cur = conn.cursor()
    for title, sql in QUERIES.items():
        cur.execute(sql)
        cols = [c[0] for c in cur.description]
        print(f"\n=== {title} ===")
        print(" | ".join(cols))
        for row in cur.fetchall():
            print(" | ".join(str(v) for v in row))
    conn.close()


if __name__ == "__main__":
    main()
