"""
Active Fire Monitoring Pipeline — main orchestrator.

Steps:
  1. Poll   — download FIRMS VIIRS + MODIS CSVs (incremental, hash-checked)
  2. Check  — data quality validation, quarantine bad rows
  3. ETL    — convert raw CSV → curated Parquet (columnar, partitioned)
  4. Query  — run DuckDB spatial analytics on curated zone
  5. Report — print rich terminal summary

Run:
    python pipeline.py              # full run
    python pipeline.py --analytics  # analytics only (skip ingestion + ETL)
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from rich.console import Console
from rich.table import Table
from rich import box

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from config import CURATED_ZONE, QUALITY_REPORT_DIR, RAW_ZONE, PROXIMITY_ALERT_KM
from firms_poller import poll
from state_manager import load, save
from quality_checks import run as quality_checks_run
from transform import transform as etl_transform
from queries import run_all as queries_run_all

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("pipeline")
console = Console()


def _banner(text: str) -> None:
    console.rule(f"[bold]{text}[/bold]")


def _print_df(df: pd.DataFrame, title: str, max_rows: int = 15) -> None:
    if df is None or df.empty:
        console.print(f"[yellow]{title}: no data[/yellow]")
        return
    table = Table(title=title, box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in df.columns:
        table.add_column(str(col), overflow="fold")
    for _, row in df.head(max_rows).iterrows():
        table.add_row(*[str(v) if pd.notna(v) else "-" for v in row])
    console.print(table)


def step_poll(state: dict) -> list[Path]:
    _banner("Step 1 — Polling NASA FIRMS")
    new_files = poll(state)
    if not new_files:
        console.print("[yellow]No new data from FIRMS. Pipeline may exit early.[/yellow]")
    else:
        for f in new_files:
            console.print(f"  [green]✓[/green] New raw file: {f}")
    return new_files


def step_quality(raw_files: list[Path]) -> list[Path]:
    _banner("Step 2 — Data Quality Checks")
    QUALITY_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    clean_files: list[Path] = []

    for raw_path in raw_files:
        try:
            df = pd.read_csv(raw_path)
        except Exception as exc:
            log.error("Cannot read %s for QC: %s", raw_path, exc)
            continue

        clean_df, report = quality_checks_run(df, raw_path)

        report_path = QUALITY_REPORT_DIR / f"{raw_path.stem}_quality.json"
        with report_path.open("w") as f:
            json.dump(
                {
                    "source_file": report.source_file,
                    "total_rows": report.total_rows,
                    "passed_rows": report.passed_rows,
                    "rejected_rows": report.rejected_rows,
                    "pass_rate_pct": report.pass_rate,
                    "issues": report.issues,
                    "missing_pct": report.missing_pct,
                    "quarantine_path": report.quarantine_path,
                },
                f,
                indent=2,
            )

        status = "[green]✓[/green]" if report.pass_rate >= 95 else "[yellow]⚠[/yellow]"
        console.print(
            f"  {status} {raw_path.name}: "
            f"{report.passed_rows:,}/{report.total_rows:,} rows passed "
            f"({report.pass_rate}%)"
        )

        if clean_df.empty:
            log.warning("All rows rejected for %s — skipping ETL.", raw_path)
            continue

        clean_path = raw_path.parent / f"clean_{raw_path.name}"
        clean_df.to_csv(clean_path, index=False)
        clean_files.append(clean_path)

    return clean_files


def step_etl(clean_files: list[Path]) -> list[Path]:
    _banner("Step 3 — ETL: CSV → Parquet")
    curated: list[Path] = []
    for path in clean_files:
        result = etl_transform(path)
        if result:
            console.print(f"  [green]✓[/green] Curated: {result}")
            curated.append(result)
        else:
            console.print(f"  [red]✗[/red] Transform failed for: {path}")
    return curated


def step_analytics() -> None:
    _banner("Step 4 — DuckDB Analytics")
    results = queries_run_all(CURATED_ZONE)

    if not results:
        console.print("[red]No analytics results — curated zone may be empty.[/red]")
        return

    if "global_summary" in results:
        _banner("Global Fire Summary")
        _print_df(results["global_summary"], "Global Summary")

    if "fires_by_region" in results:
        _banner("Fires by Region")
        _print_df(results["fires_by_region"], "Region Breakdown")

    if "top_fires_by_frp" in results:
        _banner("Top 15 Fires by Radiative Power (MW)")
        _print_df(results["top_fires_by_frp"], "Most Intense Fires")

    if "high_confidence_fires" in results:
        hc = results["high_confidence_fires"]
        console.print(
            f"\n  [bold]High-confidence detections:[/bold] {len(hc):,} fires\n"
        )

    if "fires_near_cities" in results:
        nc = results["fires_near_cities"]
        if not nc.empty:
            _banner(f"Fires Within {PROXIMITY_ALERT_KM} km of Major Cities")
            cols = ["latitude", "longitude", "frp_mw", "nearest_city", "region", "source"]
            _print_df(nc[[c for c in cols if c in nc.columns]], "Proximity Alerts", max_rows=20)
        else:
            console.print(
                f"[green]No fires within {PROXIMITY_ALERT_KM} km of monitored cities.[/green]"
            )

    if "day_night_split" in results:
        _banner("Day vs Night Fire Split")
        _print_df(results["day_night_split"], "Diurnal Pattern")

    if "sensor_comparison" in results:
        _banner("Sensor Comparison (VIIRS vs MODIS)")
        _print_df(results["sensor_comparison"], "By Source")

    enriched_dir = ROOT / "data" / "enriched"
    enriched_dir.mkdir(parents=True, exist_ok=True)
    for name, df in results.items():
        if not df.empty:
            out = enriched_dir / f"{name}.csv"
            df.to_csv(out, index=False)
    console.print(f"\n  [dim]Analytics CSVs saved → {enriched_dir}[/dim]")


def main(analytics_only: bool = False) -> None:
    run_start = datetime.now(timezone.utc)
    console.print(
        f"\n[bold red]Active Fire Monitoring Pipeline[/bold red]  "
        f"[dim]{run_start.strftime('%Y-%m-%d %H:%M:%S UTC')}[/dim]\n"
    )

    if analytics_only:
        step_analytics()
    else:
        state = load()

        raw_files   = step_poll(state)
        clean_files = step_quality(raw_files) if raw_files else []
        _           = step_etl(clean_files)   if clean_files else []

        step_analytics()

        save(state)

    elapsed = (datetime.now(timezone.utc) - run_start).total_seconds()
    console.print(f"\n[bold green]Pipeline complete[/bold green] in {elapsed:.1f}s\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Active Fire Monitoring Pipeline")
    parser.add_argument(
        "--analytics",
        action="store_true",
        help="Skip ingestion and ETL — run analytics only on existing curated data.",
    )
    args = parser.parse_args()
    main(analytics_only=args.analytics)
