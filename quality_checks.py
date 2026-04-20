"""
Quality checks — runs before any raw data is promoted to the curated zone.

Validates:
  1. Coordinate bounds        (lat ∈ [-90,90], lon ∈ [-180,180])
  2. FRP plausibility         (fire radiative power > 0 and < physical max)
  3. Required fields present  (latitude, longitude, acq_date, frp)
  4. Duplicate detection      (same lat/lon/acq_date/acq_time from same source)
  5. Confidence field values  (must be in known set)
  6. Missing values           (report % missing per column)

Design decision: rather than silently dropping bad rows, we quarantine them
to a separate "rejected" prefix in the raw zone so they can be investigated.
The pipeline continues with the clean subset — it does not fail hard on data
quality issues (a production fire monitoring system must be resilient).
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import (
    CONFIDENCE_VALID,
    FRP_MAX_PLAUSIBLE,
    LAT_MAX,
    LAT_MIN,
    LON_MAX,
    LON_MIN,
    RAW_ZONE,
)

log = logging.getLogger(__name__)

REQUIRED_COLS = ["latitude", "longitude", "acq_date", "frp"]


@dataclass
class QualityReport:
    source_file: str
    total_rows: int = 0
    passed_rows: int = 0
    rejected_rows: int = 0
    issues: dict[str, int] = field(default_factory=dict)
    missing_pct: dict[str, float] = field(default_factory=dict)
    quarantine_path: str | None = None

    @property
    def pass_rate(self) -> float:
        if self.total_rows == 0:
            return 0.0
        return round(self.passed_rows / self.total_rows * 100, 2)

    def summary(self) -> str:
        lines = [
            f"Quality Report: {self.source_file}",
            f"  Total rows    : {self.total_rows:,}",
            f"  Passed        : {self.passed_rows:,}  ({self.pass_rate}%)",
            f"  Rejected      : {self.rejected_rows:,}",
        ]
        if self.issues:
            lines.append("  Issues found:")
            for issue, count in self.issues.items():
                lines.append(f"    {issue}: {count:,} rows")
        if self.missing_pct:
            lines.append("  Missing values (% of total):")
            for col, pct in self.missing_pct.items():
                if pct > 0:
                    lines.append(f"    {col}: {pct}%")
        if self.quarantine_path:
            lines.append(f"  Quarantine file: {self.quarantine_path}")
        return "\n".join(lines)


def run(df: pd.DataFrame, source_file: Path) -> tuple[pd.DataFrame, QualityReport]:
    report = QualityReport(source_file=str(source_file), total_rows=len(df))

    missing = {
        col: round(df[col].isna().sum() / len(df) * 100, 2)
        for col in df.columns
    }
    report.missing_pct = missing

    reject_mask = pd.Series(False, index=df.index)

    missing_required = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing_required:
        log.error("Required columns absent: %s — rejecting entire file.", missing_required)
        report.issues["missing_required_columns"] = len(df)
        report.rejected_rows = len(df)
        return pd.DataFrame(columns=df.columns), report

    invalid_lat = ~df["latitude"].between(LAT_MIN, LAT_MAX)
    if invalid_lat.any():
        report.issues["invalid_latitude"] = int(invalid_lat.sum())
        reject_mask |= invalid_lat

    invalid_lon = ~df["longitude"].between(LON_MIN, LON_MAX)
    if invalid_lon.any():
        report.issues["invalid_longitude"] = int(invalid_lon.sum())
        reject_mask |= invalid_lon

    if "frp" in df.columns:
        df["frp"] = pd.to_numeric(df["frp"], errors="coerce")
        invalid_frp = df["frp"].isna() | (df["frp"] <= 0) | (df["frp"] > FRP_MAX_PLAUSIBLE)
        if invalid_frp.any():
            report.issues["invalid_frp"] = int(invalid_frp.sum())
            reject_mask |= invalid_frp

    if "confidence" in df.columns:
        df["confidence"] = df["confidence"].astype(str).str.lower().str.strip()
        invalid_conf = ~df["confidence"].isin(CONFIDENCE_VALID)
        if invalid_conf.any():
            report.issues["invalid_confidence"] = int(invalid_conf.sum())

    dup_cols = [c for c in ["latitude", "longitude", "acq_date", "acq_time", "source"] if c in df.columns]
    if dup_cols:
        dups = df.duplicated(subset=dup_cols, keep="first")
        if dups.any():
            report.issues["duplicates_removed"] = int(dups.sum())
            reject_mask |= dups

    rejected_df = df[reject_mask].copy()
    clean_df = df[~reject_mask].copy()

    report.rejected_rows = len(rejected_df)
    report.passed_rows = len(clean_df)

    if not rejected_df.empty:
        qpath = RAW_ZONE / "quarantine" / source_file.name
        qpath.parent.mkdir(parents=True, exist_ok=True)
        rejected_df.to_csv(qpath, index=False)
        report.quarantine_path = str(qpath)
        log.warning("Quarantined %d rows → %s", len(rejected_df), qpath)

    log.info(report.summary())
    return clean_df, report
