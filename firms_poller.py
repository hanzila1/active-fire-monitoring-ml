"""
FIRMS Poller — downloads active fire CSV from NASA FIRMS open data.

Design decisions:
  - Raw zone is IMMUTABLE: files are written once with a UTC timestamp in the
    filename and never overwritten. If a reprocess is needed, the original raw
    file is always there. This is the data lake raw-zone guarantee.
  - Incremental: SHA-256 hash of the downloaded bytes is stored in state.json.
    If NASA hasn't updated the file since our last run, we skip the download
    and return None so the pipeline knows nothing needs processing.
  - Two sources: VIIRS (375m resolution, 10-min latency) and MODIS (1km, ~3h).
    Both are normalised to a common schema in the ETL step.
"""

import io
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import (
    FIRMS_MODIS_URL,
    FIRMS_VIIRS_URL,
    RAW_ZONE,
    REQUEST_TIMEOUT_SECONDS,
)
from state_manager import load, save, is_new, mark_ingested

log = logging.getLogger(__name__)

SOURCES = {
    "viirs": FIRMS_VIIRS_URL,
    "modis": FIRMS_MODIS_URL,
}

VIIRS_COLS = {
    "latitude":    "latitude",
    "longitude":   "longitude",
    "bright_ti4":  "brightness",
    "scan":        "scan",
    "track":       "track",
    "acq_date":    "acq_date",
    "acq_time":    "acq_time",
    "satellite":   "satellite",
    "instrument":  "instrument",
    "confidence":  "confidence",
    "version":     "version",
    "bright_ti5":  "bright_secondary",
    "frp":         "frp",
    "daynight":    "daynight",
}

MODIS_COLS = {
    "latitude":    "latitude",
    "longitude":   "longitude",
    "brightness":  "brightness",
    "scan":        "scan",
    "track":       "track",
    "acq_date":    "acq_date",
    "acq_time":    "acq_time",
    "satellite":   "satellite",
    "instrument":  "instrument",
    "confidence":  "confidence",
    "version":     "version",
    "bright_t31":  "bright_secondary",
    "frp":         "frp",
    "daynight":    "daynight",
}

COL_MAPS = {"viirs": VIIRS_COLS, "modis": MODIS_COLS}


def _download(source_name: str, url: str) -> bytes | None:
    log.info("Downloading %s from %s", source_name.upper(), url)
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        resp.raise_for_status()
        log.info(
            "%s downloaded: %s KB",
            source_name.upper(),
            round(len(resp.content) / 1024, 1),
        )
        return resp.content
    except requests.RequestException as exc:
        log.error("Failed to download %s: %s", source_name, exc)
        return None


def _parse(content: bytes, source_name: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(content))
    col_map = COL_MAPS[source_name]
    existing = {k: v for k, v in col_map.items() if k in df.columns}
    df = df.rename(columns=existing)
    keep = list(set(existing.values()) & set(df.columns))
    df = df[keep].copy()
    df["source"] = source_name.upper()
    df["ingested_at"] = datetime.now(timezone.utc).isoformat()
    return df


def _save_raw(df: pd.DataFrame, source_name: str) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest_dir = RAW_ZONE / source_name / df["acq_date"].iloc[0]
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"fire_detections_{ts}.csv"
    df.to_csv(dest, index=False)
    log.info("Raw file written: %s (%d rows)", dest, len(df))
    return dest


def poll(state: dict) -> list[Path]:
    """
    Download all FIRMS sources, apply incremental check, write raw CSVs.
    Returns list of Paths that were newly written (empty if nothing new).
    """
    new_files: list[Path] = []

    for source_name, url in SOURCES.items():
        content = _download(source_name, url)
        if content is None:
            continue

        if not is_new(state, source_name, content):
            continue

        df = _parse(content, source_name)
        if df.empty:
            log.warning("%s returned an empty dataframe — skipping.", source_name)
            continue

        path = _save_raw(df, source_name)
        mark_ingested(state, source_name, content)
        new_files.append(path)

    log.info("Polling complete. %d new file(s) written.", len(new_files))
    return new_files
