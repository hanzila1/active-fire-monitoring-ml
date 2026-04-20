"""
ETL Transform — promotes validated raw CSVs to the curated zone as Parquet.

Design decisions explained in the README, summarised here:

  1. FORMAT: Parquet (columnar) instead of CSV.
     An analytics query reading only [latitude, longitude, frp] from a
     15-column file reads ~3/15 = 20% of the bytes vs 100% with CSV.

  2. PARTITIONING: Hive-style  date=YYYY-MM-DD / region=XXX
     Athena / DuckDB push partition predicates to the filesystem layer,
     so "fires in Africa last week" scans only those 7 × 1 partition
     directories — not the entire dataset.

  3. IMMUTABILITY: raw zone files are never touched.
     If this job has a bug, reprocess from raw without data loss.

  4. SCHEMA NORMALISATION: coordinate precision enforced to 5 d.p.
     (1-metre accuracy, sufficient for fire monitoring).
     acq_datetime is a proper UTC datetime column, not separate strings.

  5. REGION ASSIGNMENT: simple bounding-box lookup.
     Good enough for partitioning. A point outside all boxes gets
     region="other" rather than being dropped.
"""

import logging
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import CURATED_ZONE, REGIONS

log = logging.getLogger(__name__)

COORDINATE_PRECISION = 5

CURATED_SCHEMA = pa.schema([
    ("latitude",         pa.float32()),
    ("longitude",        pa.float32()),
    ("brightness",       pa.float32()),
    ("frp",              pa.float32()),
    ("confidence",       pa.string()),
    ("daynight",         pa.string()),
    ("satellite",        pa.string()),
    ("instrument",       pa.string()),
    ("source",           pa.string()),
    ("acq_date",         pa.string()),
    ("acq_time",         pa.string()),
    ("acq_datetime_utc", pa.string()),
    ("region",           pa.string()),
    ("scan",             pa.float32()),
    ("track",            pa.float32()),
    ("ingested_at",      pa.string()),
])


def _assign_region(lat: float, lon: float) -> str:
    for region_name, bounds in REGIONS.items():
        lat_lo, lat_hi = bounds["lat"]
        lon_lo, lon_hi = bounds["lon"]
        if lat_lo <= lat <= lat_hi and lon_lo <= lon <= lon_hi:
            return region_name
    return "other"


def _build_datetime(row: pd.Series) -> str:
    try:
        date_str = str(row["acq_date"]).strip()
        time_str = str(int(row["acq_time"])).zfill(4)
        return f"{date_str}T{time_str[:2]}:{time_str[2:]}:00Z"
    except Exception:
        return ""


def transform(raw_path: Path) -> Path | None:
    log.info("Transforming: %s", raw_path)

    try:
        df = pd.read_csv(raw_path)
    except Exception as exc:
        log.error("Cannot read %s: %s", raw_path, exc)
        return None

    if df.empty:
        log.warning("Empty file: %s — skipping.", raw_path)
        return None

    df["latitude"]  = df["latitude"].round(COORDINATE_PRECISION)
    df["longitude"] = df["longitude"].round(COORDINATE_PRECISION)

    df["acq_time"] = pd.to_numeric(df["acq_time"], errors="coerce").fillna(0).astype(int)
    df["acq_datetime_utc"] = df.apply(_build_datetime, axis=1)

    df["region"] = df.apply(
        lambda r: _assign_region(r["latitude"], r["longitude"]), axis=1
    )

    for col in ["brightness", "frp", "scan", "track"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")

    for col in ["confidence", "daynight", "satellite", "instrument", "source", "ingested_at"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
        else:
            df[col] = ""

    acq_date = df["acq_date"].iloc[0] if "acq_date" in df.columns else "unknown"

    table = pa.Table.from_pandas(df, preserve_index=False)

    schema_cols = [f.name for f in CURATED_SCHEMA]
    present = [c for c in schema_cols if c in table.schema.names]
    table = table.select(present)

    dest_dir = CURATED_ZONE / f"date={acq_date}"
    dest_dir.mkdir(parents=True, exist_ok=True)

    source_tag = raw_path.parent.parent.name.upper()
    dest = dest_dir / f"{source_tag}_{raw_path.stem}.parquet"

    pq.write_to_dataset(
        table,
        root_path=str(CURATED_ZONE),
        partition_cols=["acq_date", "region"],
        existing_data_behavior="overwrite_or_ignore",
        compression="snappy",
    )

    log.info(
        "Curated Parquet written: %s rows across date=%s, regions=%s",
        len(df),
        acq_date,
        df["region"].unique().tolist(),
    )
    return dest
