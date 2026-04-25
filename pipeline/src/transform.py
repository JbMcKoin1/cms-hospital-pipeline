"""
transform.py — Data Transformation Module
Transforms raw JSON data into clean, typed staging tables,
then builds final analytics-ready tables with proper joins.

Architecture: raw → staging → final (medallion-lite pattern)
"""

import duckdb
from pathlib import Path
from datetime import datetime


DATA_DIR = Path(__file__).parent.parent / "data"
DB_PATH = DATA_DIR / "database.duckdb"


def get_connection() -> duckdb.DuckDBPyConnection:
    """Get DuckDB connection."""
    return duckdb.connect(str(DB_PATH))


def build_staging_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """
    STAGING LAYER
    Purpose: Parse JSON, cast types, standardize names, light cleaning.
    No business logic — just make the data queryable.
    """
    print("\n[STAGING] Building staging tables...")
    
    # === STAGING: HOSPITAL INFO ===
    # Extracts key fields from raw JSON, handles nulls
    conn.execute("""
        CREATE OR REPLACE TABLE staging_hospitals AS
        SELECT 
            -- Primary key
            record_data->>'facility_id' AS facility_id,
            
            -- Hospital identifiers
            record_data->>'facility_name' AS facility_name,
            
            -- Location fields
            record_data->>'address' AS address,
            record_data->>'citytown' AS city,
            record_data->>'state' AS state,
            record_data->>'zip_code' AS zip_code,
            record_data->>'countyparish' AS county,

            -- Contact
            record_data->>'telephone_number' AS phone,
            
            -- Classification
            record_data->>'hospital_type' AS hospital_type,
            record_data->>'hospital_ownership' AS ownership_type,
            
            -- Emergency services flag
            CASE 
                WHEN record_data->>'emergency_services' = 'Yes' THEN TRUE
                WHEN record_data->>'emergency_services' = 'No' THEN FALSE
                ELSE NULL
            END AS has_emergency_services,
            
            -- Metadata
            ingestion_id,
            ingested_at
            
        FROM raw_hospital_info
        WHERE record_data->>'facility_id' IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY record_data->>'facility_id' 
            ORDER BY ingested_at DESC
        ) = 1  -- Deduplicate: keep most recent per facility
    """)
    
    hospital_count = conn.execute("SELECT COUNT(*) FROM staging_hospitals").fetchone()[0]
    print(f"  ✓ staging_hospitals: {hospital_count:,} records")
    
    # === STAGING: QUALITY RATINGS ===
    # Sources from raw_hospital_info which contains overall_rating and per-domain
    # measure counts (better/no_different/worse). Domain comparison labels are
    # derived from those counts to match the 'Above/Below/Same' conventions used
    # in the final layer.
    conn.execute("""
        CREATE OR REPLACE TABLE staging_quality_ratings AS
        SELECT
            record_data->>'facility_id' AS facility_id,

            -- Overall star rating (1-5)
            TRY_CAST(record_data->>'hospital_overall_rating' AS INTEGER) AS overall_rating,

            -- Mortality domain
            CASE
                WHEN TRY_CAST(record_data->>'count_of_mort_measures_better'       AS INTEGER) > 0
                 AND TRY_CAST(record_data->>'count_of_mort_measures_worse'        AS INTEGER) = 0
                THEN 'Above the national average'
                WHEN TRY_CAST(record_data->>'count_of_mort_measures_worse'        AS INTEGER) > 0
                 AND TRY_CAST(record_data->>'count_of_mort_measures_better'       AS INTEGER) = 0
                THEN 'Below the national average'
                WHEN record_data->>'count_of_mort_measures_no_different' IS NOT NULL
                THEN 'Same as the national average'
            END AS mortality_rating,

            -- Safety domain
            CASE
                WHEN TRY_CAST(record_data->>'count_of_safety_measures_better'     AS INTEGER) > 0
                 AND TRY_CAST(record_data->>'count_of_safety_measures_worse'      AS INTEGER) = 0
                THEN 'Above the national average'
                WHEN TRY_CAST(record_data->>'count_of_safety_measures_worse'      AS INTEGER) > 0
                 AND TRY_CAST(record_data->>'count_of_safety_measures_better'     AS INTEGER) = 0
                THEN 'Below the national average'
                WHEN record_data->>'count_of_safety_measures_no_different' IS NOT NULL
                THEN 'Same as the national average'
            END AS safety_rating,

            -- Readmission domain
            CASE
                WHEN TRY_CAST(record_data->>'count_of_readm_measures_better'      AS INTEGER) > 0
                 AND TRY_CAST(record_data->>'count_of_readm_measures_worse'       AS INTEGER) = 0
                THEN 'Above the national average'
                WHEN TRY_CAST(record_data->>'count_of_readm_measures_worse'       AS INTEGER) > 0
                 AND TRY_CAST(record_data->>'count_of_readm_measures_better'      AS INTEGER) = 0
                THEN 'Below the national average'
                WHEN record_data->>'count_of_readm_measures_no_different' IS NOT NULL
                THEN 'Same as the national average'
            END AS readmission_rating,

            -- Remaining domains not available as counts in this dataset
            NULL::VARCHAR AS patient_experience_rating,
            NULL::VARCHAR AS effectiveness_rating,
            NULL::VARCHAR AS timeliness_rating,
            NULL::VARCHAR AS imaging_efficiency_rating,

            -- Metadata
            ingestion_id,
            ingested_at

        FROM raw_hospital_info
        WHERE record_data->>'facility_id' IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY record_data->>'facility_id'
            ORDER BY ingested_at DESC
        ) = 1
    """)
    
    ratings_count = conn.execute("SELECT COUNT(*) FROM staging_quality_ratings").fetchone()[0]
    print(f"  ✓ staging_quality_ratings: {ratings_count:,} records")


def build_final_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """
    FINAL LAYER (Mart/Analytics)
    Purpose: Join tables, add business logic, create analysis-ready views.
    This is what Power BI connects to.
    """
    print("\n[FINAL] Building analytics tables...")
    
    # === FINAL: HOSPITAL DIRECTORY (Dimension Table) ===
    conn.execute("""
        CREATE OR REPLACE TABLE final_hospital_directory AS
        SELECT 
            h.facility_id,
            h.facility_name,
            h.city,
            h.state,
            h.zip_code,
            h.county,
            h.hospital_type,
            h.ownership_type,
            h.has_emergency_services,
            
            -- Joined quality data
            q.overall_rating,
            
            -- Derived: Rating category for easier filtering
            CASE 
                WHEN q.overall_rating >= 4 THEN 'High Performing'
                WHEN q.overall_rating >= 3 THEN 'Average'
                WHEN q.overall_rating >= 1 THEN 'Below Average'
                ELSE 'Not Rated'
            END AS rating_category,
            
            -- Latest update timestamp
            GREATEST(h.ingested_at, COALESCE(q.ingested_at, h.ingested_at)) AS last_updated
            
        FROM staging_hospitals h
        LEFT JOIN staging_quality_ratings q 
            ON h.facility_id = q.facility_id
    """)
    
    directory_count = conn.execute("SELECT COUNT(*) FROM final_hospital_directory").fetchone()[0]
    print(f"  ✓ final_hospital_directory: {directory_count:,} records")
    
    # === FINAL: STATE SUMMARY (Aggregation Table) ===
    conn.execute("""
        CREATE OR REPLACE TABLE final_state_summary AS
        SELECT 
            state,
            COUNT(*) AS total_hospitals,
            COUNT(CASE WHEN has_emergency_services THEN 1 END) AS hospitals_with_er,
            ROUND(100.0 * COUNT(CASE WHEN has_emergency_services THEN 1 END) / COUNT(*), 1) AS pct_with_er,
            
            -- Rating distribution
            COUNT(CASE WHEN overall_rating IS NOT NULL THEN 1 END) AS rated_hospitals,
            ROUND(AVG(overall_rating), 2) AS avg_rating,
            COUNT(CASE WHEN overall_rating >= 4 THEN 1 END) AS high_performing_count,
            COUNT(CASE WHEN overall_rating <= 2 THEN 1 END) AS below_avg_count,
            
            -- Ownership breakdown
            COUNT(CASE WHEN ownership_type ILIKE '%government%' THEN 1 END) AS government_owned,
            COUNT(CASE WHEN ownership_type ILIKE '%proprietary%' THEN 1 END) AS for_profit,
            COUNT(CASE WHEN ownership_type ILIKE '%voluntary%' OR ownership_type ILIKE '%non-profit%' THEN 1 END) AS non_profit,
            
            -- Hospital type breakdown
            COUNT(CASE WHEN hospital_type = 'Acute Care Hospitals' THEN 1 END) AS acute_care_count,
            COUNT(CASE WHEN hospital_type = 'Critical Access Hospitals' THEN 1 END) AS critical_access_count
            
        FROM final_hospital_directory
        GROUP BY state
        ORDER BY total_hospitals DESC
    """)
    
    state_count = conn.execute("SELECT COUNT(*) FROM final_state_summary").fetchone()[0]
    print(f"  ✓ final_state_summary: {state_count:,} records (states)")
    
    # === FINAL: QUALITY DETAILS (Fact Table) ===
    conn.execute("""
        CREATE OR REPLACE TABLE final_quality_metrics AS
        SELECT 
            q.facility_id,
            h.facility_name,
            h.state,
            h.hospital_type,
            
            q.overall_rating,
            q.mortality_rating,
            q.safety_rating,
            q.readmission_rating,
            q.patient_experience_rating,
            q.effectiveness_rating,
            q.timeliness_rating,
            q.imaging_efficiency_rating,
            
            -- Count how many domains are "above national average"
            (
                CASE WHEN q.mortality_rating = 'Above the national average' THEN 1 ELSE 0 END +
                CASE WHEN q.safety_rating = 'Above the national average' THEN 1 ELSE 0 END +
                CASE WHEN q.readmission_rating = 'Above the national average' THEN 1 ELSE 0 END +
                CASE WHEN q.patient_experience_rating = 'Above the national average' THEN 1 ELSE 0 END +
                CASE WHEN q.effectiveness_rating = 'Above the national average' THEN 1 ELSE 0 END +
                CASE WHEN q.timeliness_rating = 'Above the national average' THEN 1 ELSE 0 END +
                CASE WHEN q.imaging_efficiency_rating = 'Above the national average' THEN 1 ELSE 0 END
            ) AS domains_above_average
            
        FROM staging_quality_ratings q
        JOIN staging_hospitals h ON q.facility_id = h.facility_id
        WHERE q.overall_rating IS NOT NULL
    """)
    
    quality_count = conn.execute("SELECT COUNT(*) FROM final_quality_metrics").fetchone()[0]
    print(f"  ✓ final_quality_metrics: {quality_count:,} records")


def run_transformations() -> dict:
    """
    Main transformation orchestrator.
    Builds all staging and final tables in dependency order.
    """
    print("=" * 50)
    print("DATA TRANSFORMATION PIPELINE")
    print("=" * 50)
    
    started_at = datetime.utcnow()
    conn = get_connection()
    
    # Build layers in order
    build_staging_tables(conn)
    build_final_tables(conn)
    
    # Summary stats
    summary = {
        "tables_built": [],
        "started_at": started_at.isoformat(),
        "completed_at": datetime.utcnow().isoformat()
    }
    
    # List all tables
    tables = conn.execute("""
        SELECT table_name, 
               (SELECT COUNT(*) FROM information_schema.columns c 
                WHERE c.table_name = t.table_name) as columns
        FROM information_schema.tables t
        WHERE table_schema = 'main'
        ORDER BY table_name
    """).fetchall()
    
    print("\n[SUMMARY] Tables in database:")
    for table_name, col_count in tables:
        row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        print(f"  • {table_name}: {row_count:,} rows, {col_count} columns")
        summary["tables_built"].append({
            "name": table_name,
            "rows": row_count,
            "columns": col_count
        })
    
    conn.close()
    
    print("\n" + "=" * 50)
    print("TRANSFORMATION COMPLETE")
    print("=" * 50)
    
    return summary


if __name__ == "__main__":
    run_transformations()
