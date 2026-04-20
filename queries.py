"""
Analytics — DuckDB queries on the curated GeoParquet zone.

DuckDB reads Parquet natively and applies partition pruning automatically:
a query with WHERE acq_date = '2024-01-15' AND region = 'africa' only
reads the files under curated/acq_date=2024-01-15/region=africa/.

Query catalogue:
  1. Global fire summary          — total detections, total FRP, regions affected
  2. Top 15 most intense fires    — highest fire radiative power (MW)
  3. Fires by region              — count and avg FRP per region
  4. High-confidence fires only   — reliability filter for alerting
  5. Proximity to major cities    — Haversine distance in SQL (no extension needed)
  6. Day vs night fire split      — diurnal pattern (important for fire behaviour)
  7. Sensor comparison            — VIIRS vs MODIS detection counts
"""

import logging
from pathlib import Path

import duckdb
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import CURATED_ZONE, MAJOR_CITIES, PROXIMITY_ALERT_KM

log = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0


def _conn(curated_path: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    parquet_glob = str(curated_path / "**" / "*.parquet")
    con.execute(f"""
        CREATE OR REPLACE VIEW fires AS
        SELECT * FROM read_parquet('{parquet_glob}', hive_partitioning=true)
    """)
    return con


def _haversine_sql(lat1: str, lon1: str, lat2: float, lon2: float) -> str:
    """Returns SQL expression for Haversine distance in km."""
    return f"""
        {EARTH_RADIUS_KM} * 2 * ASIN(SQRT(
            POWER(SIN(RADIANS(({lat2}) - {lat1}) / 2), 2) +
            COS(RADIANS({lat1})) * COS(RADIANS({lat2})) *
            POWER(SIN(RADIANS(({lon2}) - {lon1}) / 2), 2)
        ))
    """.strip()


def global_summary(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("""
        SELECT
            COUNT(*)                        AS total_fire_detections,
            ROUND(SUM(frp), 1)              AS total_frp_mw,
            ROUND(AVG(frp), 2)              AS avg_frp_mw,
            COUNT(DISTINCT region)          AS regions_affected,
            COUNT(DISTINCT source)          AS data_sources,
            MIN(acq_date)                   AS earliest_detection,
            MAX(acq_date)                   AS latest_detection
        FROM fires
        WHERE frp IS NOT NULL
    """).df()


def top_fires_by_frp(con: duckdb.DuckDBPyConnection, n: int = 15) -> pd.DataFrame:
    return con.execute(f"""
        SELECT
            latitude,
            longitude,
            ROUND(frp, 1)        AS frp_mw,
            confidence,
            region,
            acq_date,
            acq_time,
            source,
            daynight
        FROM fires
        WHERE frp IS NOT NULL
        ORDER BY frp DESC
        LIMIT {n}
    """).df()


def fires_by_region(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("""
        SELECT
            region,
            COUNT(*)             AS fire_count,
            ROUND(SUM(frp), 1)   AS total_frp_mw,
            ROUND(AVG(frp), 2)   AS avg_frp_mw,
            ROUND(MAX(frp), 1)   AS max_frp_mw
        FROM fires
        WHERE frp IS NOT NULL
        GROUP BY region
        ORDER BY fire_count DESC
    """).df()


def high_confidence_fires(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("""
        SELECT
            latitude,
            longitude,
            ROUND(frp, 1)   AS frp_mw,
            region,
            acq_date,
            source
        FROM fires
        WHERE LOWER(confidence) IN ('high', 'h')
          AND frp IS NOT NULL
        ORDER BY frp DESC
    """).df()


def fires_near_cities(
    con: duckdb.DuckDBPyConnection,
    radius_km: float = PROXIMITY_ALERT_KM,
) -> pd.DataFrame:
    city_cases = "\n".join([
        f"WHEN {_haversine_sql('latitude', 'longitude', c['lat'], c['lon'])} <= {radius_km} "
        f"THEN '{c['name']}'"
        for c in MAJOR_CITIES
    ])
    city_dist_cols = ",\n".join([
        f"ROUND({_haversine_sql('latitude', 'longitude', c['lat'], c['lon'])}, 1) "
        f"AS dist_to_{c['name'].lower().replace(' ', '_')}_km"
        for c in MAJOR_CITIES
    ])

    return con.execute(f"""
        SELECT
            latitude,
            longitude,
            ROUND(frp, 1)   AS frp_mw,
            confidence,
            region,
            acq_date,
            source,
            CASE
                {city_cases}
                ELSE NULL
            END AS nearest_city,
            {city_dist_cols}
        FROM fires
        WHERE frp IS NOT NULL
          AND (
            {" OR ".join([
                f"{_haversine_sql('latitude', 'longitude', c['lat'], c['lon'])} <= {radius_km}"
                for c in MAJOR_CITIES
            ])}
          )
        ORDER BY frp DESC
    """).df()


def day_night_split(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("""
        SELECT
            UPPER(daynight)      AS period,
            COUNT(*)             AS fire_count,
            ROUND(AVG(frp), 2)   AS avg_frp_mw,
            ROUND(SUM(frp), 1)   AS total_frp_mw
        FROM fires
        WHERE daynight IS NOT NULL
          AND UPPER(daynight) IN ('D', 'N')
          AND frp IS NOT NULL
        GROUP BY daynight
        ORDER BY fire_count DESC
    """).df()


def sensor_comparison(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("""
        SELECT
            source,
            COUNT(*)             AS detections,
            ROUND(AVG(frp), 2)   AS avg_frp_mw,
            ROUND(MAX(frp), 1)   AS max_frp_mw
        FROM fires
        WHERE frp IS NOT NULL
        GROUP BY source
        ORDER BY detections DESC
    """).df()


def run_all(curated_path: Path = CURATED_ZONE) -> dict[str, pd.DataFrame]:
    parquet_files = list(curated_path.rglob("*.parquet"))
    if not parquet_files:
        log.warning("No Parquet files found in %s — run the pipeline first.", curated_path)
        return {}

    log.info("Running analytics on %d Parquet file(s)...", len(parquet_files))
    con = _conn(curated_path)

    results = {
        "global_summary":       global_summary(con),
        "top_fires_by_frp":     top_fires_by_frp(con),
        "fires_by_region":      fires_by_region(con),
        "high_confidence_fires": high_confidence_fires(con),
        "fires_near_cities":    fires_near_cities(con),
        "day_night_split":      day_night_split(con),
        "sensor_comparison":    sensor_comparison(con),
    }

    con.close()
    log.info("Analytics complete. %d queries executed.", len(results))
    return results
