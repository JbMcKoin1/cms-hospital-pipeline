"""
export.py — Export final tables for Power BI consumption

Exports DuckDB tables to Parquet/CSV for easy Power BI import.
Use this if ODBC connection isn't working.
"""

import duckdb
from pathlib import Path


DATA_DIR = Path(__file__).parent.parent / "data"
DB_PATH = DATA_DIR / "database.duckdb"
EXPORT_DIR = DATA_DIR / "exports"


def export_for_powerbi(format: str = "parquet") -> None:
    """
    Export final tables to Power BI-friendly formats.
    
    Args:
        format: 'parquet' (recommended) or 'csv'
    """
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    
    conn = duckdb.connect(str(DB_PATH))
    
    # Tables to export (only final layer)
    tables = [
        "final_hospital_directory",
        "final_state_summary",
        "final_quality_metrics"
    ]
    
    print(f"Exporting to {format.upper()}...")
    
    for table in tables:
        if format == "parquet":
            output_path = EXPORT_DIR / f"{table}.parquet"
            conn.execute(f"COPY {table} TO '{output_path}' (FORMAT PARQUET)")
        else:
            output_path = EXPORT_DIR / f"{table}.csv"
            conn.execute(f"COPY {table} TO '{output_path}' (HEADER, DELIMITER ',')")
        
        row_count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  ✓ {table} → {output_path.name} ({row_count:,} rows)")
    
    conn.close()
    
    print(f"\nExported to: {EXPORT_DIR}")
    print("\nPower BI Import Steps:")
    print("  1. Open Power BI Desktop")
    print(f"  2. Get Data → {'Parquet' if format == 'parquet' else 'Text/CSV'}")
    print(f"  3. Navigate to: {EXPORT_DIR}")
    print("  4. Select all three files")
    print("  5. Load and create relationships")


if __name__ == "__main__":
    import sys
    format = sys.argv[1] if len(sys.argv) > 1 else "parquet"
    export_for_powerbi(format)
