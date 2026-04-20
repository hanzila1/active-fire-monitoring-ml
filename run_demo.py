"""
Demo runner — full pipeline using synthetic data (no API key needed).

This is what you run to show the portfolio:
    python run_demo.py

It generates realistic fire detection data for 10 known fire-prone regions
globally, then runs every pipeline step: quality checks, ETL to Parquet,
DuckDB spatial analytics, and schema evolution tests.
"""

import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.rule import Rule

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("demo")
console = Console()

from synthetic import write_synthetic_raw
from quality_checks import run as quality_checks_run
from transform import transform as etl_transform
from queries import run_all as queries_run_all
from schema_evolution_test import run_all as run_schema_tests
from config import CURATED_ZONE, PROXIMITY_ALERT_KM

import pandas as pd


def main() -> None:
    start = datetime.now(timezone.utc)
    console.print()
    console.rule("[bold red]Active Fire Monitoring — Full Demo Pipeline[/bold red]")
    console.print(f"[dim]  {start.strftime('%Y-%m-%d %H:%M:%S UTC')}[/dim]\n")

    console.rule("[bold]Step 1 — Generating Synthetic FIRMS Data[/bold]")
    console.print("  Simulating 10 fire clusters across 6 continents...\n")
    raw_files = write_synthetic_raw(n_days_back=0)
    for f in raw_files:
        df_peek = pd.read_csv(f)
        console.print(
            f"  [green]✓[/green] {f.parent.parent.name.upper()} — "
            f"{len(df_peek):,} detections → {f}"
        )
    console.print()

    console.rule("[bold]Step 2 — Data Quality Validation[/bold]")
    clean_files: list[Path] = []
    for raw_path in raw_files:
        df = pd.read_csv(raw_path)
        clean_df, report = quality_checks_run(df, raw_path)
        status = "[green]✓[/green]" if report.pass_rate >= 95 else "[yellow]⚠[/yellow]"
        console.print(
            f"  {status} {raw_path.parent.parent.name.upper()}: "
            f"{report.passed_rows:,}/{report.total_rows:,} rows passed "
            f"({report.pass_rate}%)"
        )
        if report.issues:
            for issue, count in report.issues.items():
                console.print(f"    [dim]↳ {issue}: {count} rows[/dim]")
        if not clean_df.empty:
            clean_path = raw_path.parent / f"clean_{raw_path.name}"
            clean_df.to_csv(clean_path, index=False)
            clean_files.append(clean_path)
    console.print()

    console.rule("[bold]Step 3 — ETL: CSV → GeoParquet (columnar, partitioned)[/bold]")
    for path in clean_files:
        result = etl_transform(path)
        if result:
            parquet_files = list(CURATED_ZONE.rglob("*.parquet"))
            total_size = sum(f.stat().st_size for f in parquet_files)
            console.print(
                f"  [green]✓[/green] {path.parent.parent.name.upper()} curated. "
                f"Parquet files: {len(parquet_files)}, "
                f"total size: {total_size/1024:.1f} KB"
            )
    partitions = sorted({p.parent.name for p in CURATED_ZONE.rglob("*.parquet")})
    console.print(f"  [dim]Partitions created: {', '.join(partitions[:8])}...[/dim]\n")

    console.rule("[bold]Step 4 — DuckDB Spatial Analytics[/bold]")
    results = queries_run_all(CURATED_ZONE)

    if results:
        gs = results.get("global_summary")
        if gs is not None and not gs.empty:
            row = gs.iloc[0]
            console.print(f"\n  [bold]Global fire situation (last 24h):[/bold]")
            console.print(f"    Total detections  : [red]{int(row.get('total_fire_detections', 0)):,}[/red]")
            console.print(f"    Total FRP         : {float(row.get('total_frp_mw', 0)):,.1f} MW")
            console.print(f"    Avg FRP per fire  : {float(row.get('avg_frp_mw', 0)):.1f} MW")
            console.print(f"    Regions affected  : {int(row.get('regions_affected', 0))}")
            console.print(f"    Data sources      : {int(row.get('data_sources', 0))} (VIIRS + MODIS)\n")

        rbr = results.get("fires_by_region")
        if rbr is not None and not rbr.empty:
            console.print(f"  [bold]Detections by region:[/bold]")
            for _, r in rbr.iterrows():
                bar = "█" * min(40, int(r["fire_count"] / 20))
                console.print(
                    f"    {str(r['region']):18s} {bar} {int(r['fire_count']):,}"
                )
            console.print()

        top = results.get("top_fires_by_frp")
        if top is not None and not top.empty:
            console.print(f"  [bold]Top 5 most intense fires:[/bold]")
            for i, r in top.head(5).iterrows():
                console.print(
                    f"    #{i+1}  lat={r['latitude']:.3f}  lon={r['longitude']:.3f}  "
                    f"FRP=[red]{r['frp_mw']} MW[/red]  region={r['region']}  "
                    f"conf={r['confidence']}  src={r['source']}"
                )
            console.print()

        nc = results.get("fires_near_cities")
        if nc is not None and not nc.empty:
            console.print(
                f"  [bold][red]PROXIMITY ALERT[/red] — {len(nc)} fire(s) within "
                f"{PROXIMITY_ALERT_KM} km of major cities:[/bold]"
            )
            city_col = "nearest_city" if "nearest_city" in nc.columns else None
            for _, r in nc.head(8).iterrows():
                city = r.get("nearest_city", "unknown") if city_col else "monitored city"
                console.print(
                    f"    [red]→[/red] Near [bold]{city}[/bold] | "
                    f"lat={r['latitude']:.3f} lon={r['longitude']:.3f} | "
                    f"FRP={r['frp_mw']} MW | {r['source']}"
                )
        else:
            console.print(f"  [green]No fires within {PROXIMITY_ALERT_KM} km of monitored cities.[/green]")
        console.print()

        dn = results.get("day_night_split")
        if dn is not None and not dn.empty:
            console.print("  [bold]Diurnal pattern (D=Daytime / N=Nighttime):[/bold]")
            for _, r in dn.iterrows():
                label = "Daytime" if str(r["period"]) == "D" else "Nighttime"
                console.print(
                    f"    {label:12s} {int(r['fire_count']):,} detections  "
                    f"avg FRP {float(r['avg_frp_mw']):.1f} MW"
                )
        console.print()

        sc = results.get("sensor_comparison")
        if sc is not None and not sc.empty:
            console.print("  [bold]Sensor comparison:[/bold]")
            for _, r in sc.iterrows():
                console.print(
                    f"    {str(r['source']):8s}  {int(r['detections']):,} detections  "
                    f"avg FRP {float(r['avg_frp_mw']):.1f} MW  "
                    f"max FRP {float(r['max_frp_mw']):.1f} MW"
                )
        console.print()

        enriched_dir = ROOT / "data" / "enriched"
        enriched_dir.mkdir(parents=True, exist_ok=True)
        for name, df in results.items():
            if not df.empty:
                df.to_csv(enriched_dir / f"{name}.csv", index=False)
        console.print(f"  [dim]All query results saved → data/enriched/[/dim]\n")

    console.rule("[bold]Step 5 — Schema Evolution & Resilience Tests[/bold]")
    logging.disable(logging.CRITICAL)
    all_passed = run_schema_tests()
    logging.disable(logging.NOTSET)

    elapsed = (datetime.now(timezone.utc) - start).total_seconds()
    console.print()
    console.rule(
        f"[bold {'green' if all_passed else 'yellow'}]"
        f"Demo complete in {elapsed:.1f}s — pipeline fully operational"
        f"[/bold {'green' if all_passed else 'yellow'}]"
    )
    console.print(
        "\n[dim]  Run with real NASA FIRMS data: update config.py URLs, "
        "then python pipeline.py[/dim]\n"
    )


if __name__ == "__main__":
    main()
