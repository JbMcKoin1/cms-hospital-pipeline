# CMS Hospital Data Pipeline

An end-to-end data pipeline that ingests hospital data from the CMS (Centers for Medicare & Medicaid Services) public API, transforms it through staging layers, and serves clean analytics tables to Power BI.

![Pipeline Architecture](https://img.shields.io/badge/Pipeline-API→DuckDB→PowerBI-blue)
![Python](https://img.shields.io/badge/Python-3.9+-green)
![DuckDB](https://img.shields.io/badge/Database-DuckDB-yellow)

---

## 🎯 What This Project Demonstrates

| Skill | Evidence |
|-------|----------|
| **API Integration** | Paginated data extraction from REST API with error handling |
| **Data Modeling** | Raw → Staging → Final layer architecture |
| **SQL Transformations** | Window functions, CTEs, type casting, business logic |
| **Pipeline Orchestration** | Single-command execution with idempotent operations |
| **Documentation** | Clear README explaining *why*, not just *what* |

---

## 🏗️ Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   CMS API       │────▶│    DuckDB       │────▶│   Power BI      │
│  (Source)       │     │  (Warehouse)    │     │  (BI Layer)     │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                               │
                    ┌──────────┴──────────┐
                    ▼                     ▼
              ┌──────────┐         ┌──────────┐
              │   RAW    │         │  FINAL   │
              │ (JSON)   │────────▶│ (Clean)  │
              └──────────┘         └──────────┘
                    │                     ▲
                    ▼                     │
              ┌──────────┐               │
              │ STAGING  │───────────────┘
              │ (Typed)  │
              └──────────┘
```

### Data Layers Explained

| Layer | Tables | Purpose |
|-------|--------|---------|
| **Raw** | `raw_hospital_info`, `raw_quality_ratings` | Exact API response stored as JSON. Immutable audit trail. |
| **Staging** | `staging_hospitals`, `staging_quality_ratings` | Parsed JSON → typed columns. Deduplication. No business logic. |
| **Final** | `final_hospital_directory`, `final_state_summary`, `final_quality_metrics` | Joined, enriched, aggregated. Ready for BI consumption. |

---

## 📊 Data Model

```
final_hospital_directory (Dimension)
├── facility_id (PK)
├── facility_name
├── city, state, zip_code, county
├── hospital_type
├── ownership_type
├── has_emergency_services
├── overall_rating
└── rating_category (derived)

final_state_summary (Aggregate)
├── state (PK)
├── total_hospitals
├── hospitals_with_er
├── avg_rating
├── high_performing_count
└── ownership breakdown...

final_quality_metrics (Fact)
├── facility_id (FK)
├── overall_rating
├── mortality_rating
├── safety_rating
├── ... (7 quality domains)
└── domains_above_average (derived)
```

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd pipeline
pip install -r requirements.txt
```

### 2. Run the Pipeline

```bash
cd pipeline

# Full pipeline (ingest + transform + export)
python run_pipeline.py
python src/export.py

# Or run steps separately
python run_pipeline.py --ingest      # Fetch from API only
python run_pipeline.py --transform   # Build tables only

# Fresh start (clears existing data)
python run_pipeline.py --refresh && python src/export.py
```

### 3. Connect Power BI

Parquet exports in `pipeline/data/exports/` are committed to the repo — Power BI
can connect immediately without running the pipeline first.

See `report/SETUP.md` for step-by-step instructions on saving your `.pbip` file
and parameterizing the data path so it works across machines.

---

## 💡 Design Decisions

### Why DuckDB?

| Consideration | DuckDB | PostgreSQL | SQLite |
|--------------|--------|------------|--------|
| Zero config needed | ✅ | ❌ | ✅ |
| Analytical queries | ✅ Fast | ✅ | ❌ Slow |
| JSON support | ✅ Native | ✅ | ⚠️ Limited |
| Power BI compatible | ✅ ODBC | ✅ | ⚠️ |
| Portable (single file) | ✅ | ❌ | ✅ |

**Decision**: DuckDB gives analytical performance without infrastructure overhead. A real production system might use Snowflake/BigQuery, but the *pattern* is identical.

### Why Raw → Staging → Final?

This is the **Medallion Architecture** (Bronze → Silver → Gold), adapted:

1. **Raw (Bronze)**: 
   - Store API response verbatim as JSON
   - If the API schema changes, raw data isn't corrupted
   - Enables replay: re-transform without re-fetching
   
2. **Staging (Silver)**:
   - Parse JSON into typed columns
   - Handle nulls, duplicates
   - **No business logic** — just make it queryable
   
3. **Final (Gold)**:
   - Join tables, add derived fields
   - Aggregate for dashboards
   - This is the "contract" with BI consumers

**Why it matters**: If a business rule changes (e.g., "High Performing" threshold moves from 4→3.5), I only update the Final layer. Staging remains stable.

### Why Store JSON in Raw Tables?

```sql
-- Raw table stores full API response
CREATE TABLE raw_hospital_info (
    ingestion_id VARCHAR,
    ingested_at TIMESTAMP,
    record_data JSON  -- The entire API record
)
```

**Benefits**:
- **Schema flexibility**: API adds new fields? Already captured.
- **Debugging**: See exactly what the API returned.
- **Replay**: Re-run transformations without API calls.

**Tradeoff**: Slightly larger storage. Worth it for auditability.

---

## 🔄 How This Mirrors Production Pipelines

| This Project | Production Equivalent |
|--------------|----------------------|
| `python run_pipeline.py` | Airflow DAG / dbt Cloud job |
| `requests.get()` | Fivetran / Airbyte connector |
| DuckDB | Snowflake / BigQuery / Redshift |
| `CREATE OR REPLACE TABLE` | dbt model with `materialized='table'` |
| `ingestion_log` table | Airflow XComs / metadata tables |
| Power BI | Looker / Tableau / Metabase |

The *complexity* scales, but the *pattern* doesn't change:
1. Extract from source
2. Land raw data
3. Transform in layers
4. Serve to BI

---

## 📁 Project Structure

```
/
├── README.md
├── .gitignore
│
├── /pipeline
│   ├── run_pipeline.py          # Main entry point
│   ├── requirements.txt
│   ├── /src
│   │   ├── ingest.py            # API extraction → raw tables
│   │   ├── transform.py         # raw → staging → final
│   │   ├── export.py            # Export final tables to Parquet
│   │   └── diagnose.py          # Inspect database state
│   └── /data
│       ├── database.duckdb      # Generated — gitignored
│       └── /exports             # Parquet files — tracked in git
│           ├── final_hospital_directory.parquet
│           ├── final_state_summary.parquet
│           └── final_quality_metrics.parquet
│
└── /report
    ├── SETUP.md                 # Instructions for saving .pbip here
    ├── POWERBI_GUIDE.md         # Visuals, DAX measures, color scheme
    ├── *.pbip                   # Power BI entry point (add yours here)
    ├── *.Dataset/               # Semantic model — tracked in git
    └── *.Report/                # Report pages — tracked in git
```

---

## 📈 Suggested Power BI Visuals

**Page 1: National Overview**
- Card: Total Hospitals
- Map: Hospitals by State (color by avg rating)
- Bar Chart: Hospital Count by Ownership Type
- Donut: Rating Distribution

**Page 2: Quality Deep Dive**
- Scatter: Rating vs. Emergency Services %
- Table: Top 10 States by Avg Rating
- Slicer: Filter by Hospital Type

**Relationships in Power BI**:
```
final_hospital_directory.state → final_state_summary.state (many-to-one)
final_hospital_directory.facility_id → final_quality_metrics.facility_id (one-to-one)
```

---

## 🔧 Extending This Pipeline

**Add incremental loading**:
```python
# In ingest.py, track last ingestion timestamp
last_run = get_last_successful_run()
new_records = fetch_cms_data(modified_since=last_run)
```

**Add data quality checks**:
```python
# After staging
assert conn.execute("SELECT COUNT(*) FROM staging_hospitals WHERE facility_id IS NULL").fetchone()[0] == 0
```

**Add dbt**:
```yaml
# models/staging/stg_hospitals.sql
SELECT * FROM {{ source('raw', 'raw_hospital_info') }}
```

---

## 📚 Data Source

- **Provider**: Centers for Medicare & Medicaid Services (CMS)
- **API**: [CMS Provider Data API](https://data.cms.gov/provider-data/)
- **Datasets Used**:
  - Hospital General Information (`xubh-q36u`)
  - Hospital Quality Star Ratings (`dgck-syfz`)
- **Update Frequency**: CMS updates quarterly
- **License**: Public domain (U.S. Government)

---

## ✅ Definition of Done

- [x] One command runs ingestion + transformation
- [x] Data persists in DuckDB
- [x] Power BI can read final tables
- [x] README explains architecture decisions
- [x] Code handles errors and edge cases
- [x] Tables are idempotent (re-runnable)
