"""
Synthetic FIRMS data generator — mirrors the exact schema of real NASA FIRMS
VIIRS and MODIS CSVs so the entire pipeline can be tested without a network
connection or API key.

Used for:
  - Local development before you have a FIRMS account
  - CI/CD pipeline (GitHub Actions) — runs on every push to verify integrity
  - Demonstrating the pipeline to stakeholders without live credentials

The data is seeded so results are reproducible. Fire clusters are placed in
geographically realistic locations (known fire-prone regions) with physically
plausible values for brightness, FRP, and confidence scores.
"""

import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import RAW_ZONE

random.seed(42)

TODAY = date.today().isoformat()
NOW_UTC = datetime.now(timezone.utc).isoformat()

FIRE_CLUSTERS = [
    {"name": "Amazon Basin",          "lat_c": -5.0,  "lon_c": -63.0, "spread": 8.0,  "n": 420},
    {"name": "Congo Basin",           "lat_c":  0.5,  "lon_c":  24.0, "spread": 7.0,  "n": 380},
    {"name": "Australian Outback",    "lat_c": -25.0, "lon_c": 133.0, "spread": 9.0,  "n": 310},
    {"name": "Siberian Taiga",        "lat_c":  62.0, "lon_c": 108.0, "spread": 6.0,  "n": 270},
    {"name": "California Foothills",  "lat_c":  37.5, "lon_c":-120.0, "spread": 3.0,  "n": 140},
    {"name": "Indonesian Peatlands",  "lat_c":  -1.5, "lon_c": 114.0, "spread": 4.0,  "n": 190},
    {"name": "Savannah West Africa",  "lat_c":  10.0, "lon_c":  -2.0, "spread": 6.0,  "n": 250},
    {"name": "Canadian Boreal",       "lat_c":  56.0, "lon_c":-105.0, "spread": 5.0,  "n": 180},
    {"name": "Southern Europe",       "lat_c":  40.0, "lon_c":  15.0, "spread": 2.5,  "n": 90},
    {"name": "Cerrado Brazil",        "lat_c": -15.0, "lon_c": -50.0, "spread": 7.0,  "n": 300},
]

CONFIDENCE_VIIRS = ["low", "nominal", "high"]
CONFIDENCE_MODIS = ["l", "n", "h"]
DAYNIGHT = ["D", "N"]


def _jitter(center: float, spread: float) -> float:
    return round(center + random.gauss(0, spread / 2), 5)


def _acq_time() -> int:
    hour = random.randint(0, 23)
    minute = random.choice([0, 15, 30, 45])
    return hour * 100 + minute


def _frp_mw(cluster_name: str) -> float:
    if "Peat" in cluster_name or "Amazon" in cluster_name:
        return round(abs(random.gauss(280, 120)), 1)
    if "Siberian" in cluster_name or "Boreal" in cluster_name:
        return round(abs(random.gauss(150, 80)), 1)
    if "California" in cluster_name or "Europe" in cluster_name:
        return round(abs(random.gauss(90, 60)), 1)
    return round(abs(random.gauss(120, 70)), 1)


def generate_viirs(n_days_back: int = 1) -> pd.DataFrame:
    rows = []
    for cluster in FIRE_CLUSTERS:
        acq_date = (date.today() - timedelta(days=n_days_back)).isoformat()
        for _ in range(cluster["n"]):
            lat = _jitter(cluster["lat_c"], cluster["spread"])
            lon = _jitter(cluster["lon_c"], cluster["spread"])
            lat = max(-90.0, min(90.0, lat))
            lon = max(-180.0, min(180.0, lon))
            t = _acq_time()
            rows.append({
                "latitude":    lat,
                "longitude":   lon,
                "bright_ti4":  round(random.uniform(310, 480), 1),
                "scan":        round(random.uniform(0.38, 2.0), 2),
                "track":       round(random.uniform(0.36, 1.9), 2),
                "acq_date":    acq_date,
                "acq_time":    t,
                "satellite":   "N",
                "instrument":  "VIIRS",
                "confidence":  random.choice(CONFIDENCE_VIIRS),
                "version":     "2.0NRT",
                "bright_ti5":  round(random.uniform(290, 340), 1),
                "frp":         _frp_mw(cluster["name"]),
                "daynight":    "D" if 600 <= t <= 1800 else "N",
            })
    df = pd.DataFrame(rows)
    df["source"] = "VIIRS"
    df["ingested_at"] = NOW_UTC
    return df


def generate_modis(n_days_back: int = 1) -> pd.DataFrame:
    rows = []
    for cluster in FIRE_CLUSTERS:
        acq_date = (date.today() - timedelta(days=n_days_back)).isoformat()
        n = max(20, cluster["n"] // 3)
        for _ in range(n):
            lat = _jitter(cluster["lat_c"], cluster["spread"])
            lon = _jitter(cluster["lon_c"], cluster["spread"])
            lat = max(-90.0, min(90.0, lat))
            lon = max(-180.0, min(180.0, lon))
            t = _acq_time()
            rows.append({
                "latitude":    lat,
                "longitude":   lon,
                "brightness":  round(random.uniform(315, 510), 1),
                "scan":        round(random.uniform(1.0, 4.8), 2),
                "track":       round(random.uniform(1.0, 2.0), 2),
                "acq_date":    acq_date,
                "acq_time":    t,
                "satellite":   "Terra" if random.random() > 0.5 else "Aqua",
                "instrument":  "MODIS",
                "confidence":  str(random.randint(20, 100)),
                "version":     "6.1NRT",
                "bright_t31":  round(random.uniform(290, 330), 1),
                "frp":         _frp_mw(cluster["name"]),
                "daynight":    "D" if 600 <= t <= 1800 else "N",
            })
    df = pd.DataFrame(rows)
    df["source"] = "MODIS"
    df["ingested_at"] = NOW_UTC

    conf_map = {"l": "l", "n": "n", "h": "h"}
    df["confidence"] = df["confidence"].apply(
        lambda v: random.choice(CONFIDENCE_MODIS) if not v.isdigit()
        else ("l" if int(v) < 40 else "h" if int(v) >= 80 else "n")
    )
    return df


def write_synthetic_raw(n_days_back: int = 0) -> list[Path]:
    written: list[Path] = []
    acq_date = (date.today() - timedelta(days=n_days_back)).isoformat()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    for source_name, generator in [("viirs", generate_viirs), ("modis", generate_modis)]:
        df = generator(n_days_back=n_days_back)
        dest_dir = RAW_ZONE / source_name / acq_date
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"fire_detections_{ts}.csv"
        df.to_csv(dest, index=False)
        written.append(dest)

    return written
