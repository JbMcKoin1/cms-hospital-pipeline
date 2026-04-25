"""
ingest.py — Data Ingestion Module
Pulls hospital data from CMS (Centers for Medicare & Medicaid Services) public API
and loads raw JSON into DuckDB for downstream transformation.

Data Source: CMS Provider Data API
- Hospital General Information
- Hospital Quality Ratings
"""

import requests
import json
from datetime import datetime
from pathlib import Path
import duckdb


# === CONFIGURATION ===
CMS_API_BASE = "https://data.cms.gov/provider-data/api/1/datastore/query"

# Dataset identifiers (CMS Provider Data Catalog)
DATASETS = {
    "hospital_info": "xubh-q36u",      # Hospital General Information
    "quality_ratings": "dgck-syfz",     # Hospital Quality Star Ratings
}

DATA_DIR = Path(__file__).parent.parent / "data"
DB_PATH = DATA_DIR / "database.duckdb"


def fetch_cms_data(dataset_id: str, limit: int = 500, offset: int = 0) -> list[dict]:
    """
    Fetch data from CMS Provider Data API.
    
    Args:
        dataset_id: CMS dataset identifier
        limit: Number of records per request (max 500)
        offset: Pagination offset
    
    Returns:
        List of records as dictionaries
    """
    url = f"{CMS_API_BASE}/{dataset_id}/0"
    params = {
        "limit": limit,
        "offset": offset,
    }
    
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    
    data = response.json()
    return data.get("results", [])


def fetch_all_records(dataset_id: str, max_records: int = 2000) -> list[dict]:
    """
    Paginate through API to fetch multiple batches.
    Caps at max_records to keep demo lightweight.
    """
    all_records = []
    offset = 0
    batch_size = 500
    
    while len(all_records) < max_records:
        print(f"  Fetching batch at offset {offset}...")
        batch = fetch_cms_data(dataset_id, limit=batch_size, offset=offset)
        
        if not batch:
            break
            
        all_records.extend(batch)
        offset += batch_size
        
        # Respect rate limits
        if len(batch) < batch_size:
            break
    
    return all_records[:max_records]


def init_database() -> duckdb.DuckDBPyConnection:
    """Initialize DuckDB database and create raw tables if needed."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(DB_PATH))
    
    # Create raw tables with flexible JSON storage
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_hospital_info (
            ingestion_id VARCHAR,
            ingested_at TIMESTAMP,
            record_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_quality_ratings (
            ingestion_id VARCHAR,
            ingested_at TIMESTAMP,
            record_data JSON
        )
    """)
    
    # Track ingestion runs
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ingestion_log (
            ingestion_id VARCHAR PRIMARY KEY,
            dataset_name VARCHAR,
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            records_fetched INTEGER,
            status VARCHAR
        )
    """)
    
    return conn


def load_raw_data(conn: duckdb.DuckDBPyConnection, 
                  table_name: str, 
                  records: list[dict],
                  ingestion_id: str) -> int:
    """
    Load raw API response into DuckDB.
    Stores each record as JSON for schema flexibility.
    """
    ingested_at = datetime.utcnow()
    
    # Prepare records for insertion
    rows = [
        (ingestion_id, ingested_at, json.dumps(record))
        for record in records
    ]
    
    # Bulk insert
    conn.executemany(
        f"INSERT INTO {table_name} (ingestion_id, ingested_at, record_data) VALUES (?, ?, ?)",
        rows
    )
    
    return len(rows)


def run_ingestion(full_refresh: bool = False) -> dict:
    """
    Main ingestion orchestrator.
    
    Args:
        full_refresh: If True, truncates existing raw data before loading
    
    Returns:
        Summary of ingestion run
    """
    print("=" * 50)
    print("CMS HOSPITAL DATA INGESTION")
    print("=" * 50)
    
    ingestion_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    started_at = datetime.utcnow()
    
    conn = init_database()
    summary = {"ingestion_id": ingestion_id, "datasets": {}}
    
    if full_refresh:
        print("\n[!] Full refresh mode — clearing existing raw data...")
        conn.execute("DELETE FROM raw_hospital_info")
        conn.execute("DELETE FROM raw_quality_ratings")
    
    # Ingest each dataset
    dataset_table_map = {
        "hospital_info": "raw_hospital_info",
        "quality_ratings": "raw_quality_ratings",
    }
    
    for dataset_name, dataset_id in DATASETS.items():
        print(f"\n→ Fetching {dataset_name}...")
        table_name = dataset_table_map[dataset_name]
        
        try:
            records = fetch_all_records(dataset_id)
            count = load_raw_data(conn, table_name, records, ingestion_id)
            
            summary["datasets"][dataset_name] = {
                "status": "success",
                "records": count
            }
            print(f"  ✓ Loaded {count} records into {table_name}")
            
        except Exception as e:
            summary["datasets"][dataset_name] = {
                "status": "failed",
                "error": str(e)
            }
            print(f"  ✗ Failed: {e}")
    
    # Log the ingestion run
    completed_at = datetime.utcnow()
    total_records = sum(
        d.get("records", 0) 
        for d in summary["datasets"].values()
    )
    
    conn.execute("""
        INSERT INTO ingestion_log 
        VALUES (?, 'all', ?, ?, ?, 'completed')
    """, [ingestion_id, started_at, completed_at, total_records])
    
    conn.close()
    
    print("\n" + "=" * 50)
    print(f"INGESTION COMPLETE — ID: {ingestion_id}")
    print(f"Total records: {total_records}")
    print("=" * 50)
    
    return summary


if __name__ == "__main__":
    run_ingestion(full_refresh=True)
