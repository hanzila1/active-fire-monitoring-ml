from pathlib import Path

content = '''# AetherFire Geo

AetherFire Geo is a modern geospatial fire intelligence platform that combines live NASA FIRMS fire detection data with a production-ready data engineering pipeline and a dynamic web dashboard.

The system ingests satellite detections, validates and enriches them, stores them in high-performance GeoParquet, and visualizes fire hotspots with advanced map-based analytics.

---

## 🚀 What’s included

- **Full ETL pipeline** for NASA FIRMS fire data (VIIRS + MODIS)
- **Incremental ingestion** with hash-based deduplication
- **Data quality validation** with quarantine and reporting
- **GeoParquet output** for fast analytics
- **DuckDB spatial queries** for proximity alerts and regional summaries
- **Modern frontend dashboard** with Leaflet, Chart.js, and interactive filtering

---

## 🧠 Architecture

```mermaid
flowchart LR
    A[NASA FIRMS CSVs] --> B[Ingestion + Incremental Polling]
    B --> C[Quality Validation]
    C --> D[GeoParquet ETL]
    D --> E[DuckDB Spatial Analytics]
    E --> F[CSV/Frontend API Export]
    F --> G[AetherFire Geo Dashboard]
```

---

## 🧩 Pipeline overview

```mermaid
flowchart TD
    subgraph ETL
        I[Raw Downloads] --> Q[Validation Checks]
        Q --> P[GeoParquet Transform]
        P --> A[Partition by date + region]
    end
    subgraph Analytics
        A --> S[DuckDB Queries]
        S --> U[Enriched CSV outputs]
    end
    subgraph Frontend
        U --> V[Express API]
        V --> W[Leaflet Dashboard]
    end
    I -->|Quarantine| X[Bad row archive]
```

### Pipeline steps

1. **Ingest CSV files** from NASA FIRMS
2. **Validate data quality** (coordinates, FRP, required fields, duplicates)
3. **Quarantine invalid rows** instead of dropping them silently
4. **Transform to GeoParquet** partitioned by `acq_date` and `region`
5. **Run DuckDB queries** for fire counts, regional summaries, and city proximity
6. **Export analytics CSVs** for dashboard consumption

---

## 🌍 Dashboard overview

AetherFire Geo includes a full desktop-style geospatial dashboard:

- **Interactive world map** with fire markers and intensity bubbles
- **Layer controls** for heatmap, cluster view, base map selection, and risk zones
- **Search and measurement tools** for rapid spatial exploration
- **Analytics panel** with charts, filters, and proximity alerts
- **Responsive design** for modern web usage

---

## 📁 Project structure

```text
active-fire-monitoring-pipeline/
├── .gitignore
├── README.md
├── config.py
├── pipeline.py
├── quality_checks.py
├── queries.py
├── run_demo.py
├── run_full_system.bat
├── schema_evolution_test.py
├── state_manager.py
├── transform.py
├── synthetic.py
├── firms_poller.py
├── data/                  # Raw, curated, and enriched outputs
├── reports/               # Validation and pipeline reports
└── frontend/              # Modern geospatial dashboard
    ├── index.html
    ├── styles.css
    ├── app.js
    ├── server.js
    └── package.json
```

---

## ⚡ Quick start

```bash
# 1. Install Python dependencies
pip install rich pandas pyarrow duckdb requests

# 2. Install frontend dependencies
cd frontend && npm install

# 3. Run the backend pipeline
cd ..
python pipeline.py

# 4. Start the dashboard
cd frontend
npm start

# 5. Open the dashboard
http://localhost:3000
```

---

## 🛠️ Recommended workflow

- `python run_demo.py`: demo data mode for local testing
- `python pipeline.py`: full real-data run using NASA FIRMS
- `npm start`: launch the dashboard server
- `run_full_system.bat`: run the full pipeline and frontend together (Windows)

---

## 📌 Why this repo matters

This project is designed as a modern, production-ready proof-of-concept for geospatial wildfire monitoring:

- **Architecture-first**: clearly separated ingestion, validation, ETL, analytics, and UI
- **Data quality-safe**: invalid data is quarantined and reported
- **Cloud-agnostic**: everything runs locally with open-source tooling
- **Developer-friendly**: easy to inspect, extend, and test
- **Production patterns**: partitioning, immutability, incremental load, schema evolution

---

## 📄 Notes for GitHub

If you want this pushed to GitHub as `hanzila1/aetherfire-geo`, I can complete the remote setup once GitHub authentication is available on this machine.

If you prefer, I can also help add GitHub Actions, repository badges, and release automation next.
'''
Path('README.md').write_text(content, encoding='utf-8')
