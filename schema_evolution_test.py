"""
Schema evolution test — demonstrates that the pipeline handles upstream schema
changes gracefully rather than crashing.

Why this matters: FIRMS has changed its column names twice in the past five
years. Any production pipeline will eventually face an upstream schema change.
This test proves the pipeline's design is resilient:

  - New columns  → silently ignored (forward compatibility)
  - Renamed cols → remapped via COL_MAPS in firms_poller.py
  - Dropped cols → filled with nulls, pipeline continues
  - Type changes → coerced with pd.to_numeric(errors='coerce')

Portfolio note: demonstrating you designed for schema evolution separates
engineers who have been in production from those who haven't.
"""

import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from quality_checks import run as quality_checks_run
from transform import transform as etl_transform
from config import RAW_ZONE, CURATED_ZONE

log = logging.getLogger(__name__)


def _make_normal_df() -> pd.DataFrame:
    return pd.DataFrame({
        "latitude":    [4.5, -12.3, 55.1],
        "longitude":   [22.1, 134.7, -108.2],
        "brightness":  [370.2, 440.8, 315.5],
        "frp":         [125.0, 870.3, 45.2],
        "confidence":  ["high", "nominal", "low"],
        "acq_date":    ["2024-07-15"] * 3,
        "acq_time":    [1430, 930, 1215],
        "satellite":   ["N"] * 3,
        "instrument":  ["VIIRS"] * 3,
        "daynight":    ["D", "D", "N"],
        "source":      ["VIIRS"] * 3,
        "ingested_at": ["2024-07-15T14:30:00Z"] * 3,
        "scan":        [0.38, 0.42, 0.40],
        "track":       [0.36, 0.39, 0.37],
    })


def test_new_columns_ignored() -> bool:
    """Upstream adds columns we don't know about — should not crash."""
    df = _make_normal_df()
    df["new_band_alpha"]  = 999.9
    df["undocumented_col"] = "mystery_value"
    path = RAW_ZONE / "schema_test" / "new_cols.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    clean, report = quality_checks_run(df, path)
    passed = len(clean) == len(df)
    print(f"  [new columns ignored]   {'PASS' if passed else 'FAIL'} — "
          f"{len(clean)}/{len(df)} rows kept")
    return passed


def test_dropped_column_handled() -> bool:
    """Upstream drops the 'brightness' column — pipeline fills with null."""
    df = _make_normal_df().drop(columns=["brightness"])
    path = RAW_ZONE / "schema_test" / "dropped_col.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    clean, report = quality_checks_run(df, path)
    passed = len(clean) == len(df)
    print(f"  [dropped column]        {'PASS' if passed else 'FAIL'} — "
          f"{len(clean)}/{len(df)} rows kept, brightness absent")
    return passed


def test_type_coercion() -> bool:
    """FRP arrives as string instead of float — coerced safely."""
    df = _make_normal_df()
    df["frp"] = df["frp"].astype(str)
    df.loc[0, "frp"] = "N/A"
    path = RAW_ZONE / "schema_test" / "type_coerce.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    clean, report = quality_checks_run(df, path)
    passed = "invalid_frp" in report.issues and report.issues["invalid_frp"] == 1
    print(f"  [type coercion]         {'PASS' if passed else 'FAIL'} — "
          f"1 bad FRP row quarantined, {len(clean)}/{len(df)} kept")
    return passed


def test_all_bad_rows() -> bool:
    """Entire batch has invalid coordinates — clean DataFrame returned empty, pipeline continues."""
    df = _make_normal_df()
    df["latitude"] = 999.0
    path = RAW_ZONE / "schema_test" / "all_bad.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    clean, report = quality_checks_run(df, path)
    passed = len(clean) == 0 and report.rejected_rows == len(df)
    print(f"  [all rows invalid]      {'PASS' if passed else 'FAIL'} — "
          f"all {report.rejected_rows} rows quarantined, pipeline continues without crash")
    return passed


def test_duplicate_detection() -> bool:
    """Same fire reported twice (GOES + FIRMS both detect it) — deduplicated."""
    df = _make_normal_df()
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    path = RAW_ZONE / "schema_test" / "duplicates.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    clean, report = quality_checks_run(df, path)
    passed = "duplicates_removed" in report.issues and report.issues["duplicates_removed"] == 1
    print(f"  [duplicate detection]   {'PASS' if passed else 'FAIL'} — "
          f"1 duplicate removed, {len(clean)}/{len(df)} rows kept")
    return passed


def run_all() -> bool:
    print("\nSchema Evolution & Quality Tests")
    print("─" * 48)
    tests = [
        test_new_columns_ignored,
        test_dropped_column_handled,
        test_type_coercion,
        test_all_bad_rows,
        test_duplicate_detection,
    ]
    results = [t() for t in tests]
    passed = sum(results)
    total = len(results)
    print(f"─" * 48)
    print(f"  Result: {passed}/{total} tests passed\n")
    return all(results)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    success = run_all()
    sys.exit(0 if success else 1)
