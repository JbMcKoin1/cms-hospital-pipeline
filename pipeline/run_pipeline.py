#!/usr/bin/env python3
"""
run_pipeline.py — Main Pipeline Orchestrator
Executes the full ETL pipeline: Ingest → Transform

Usage:
    python run_pipeline.py              # Run full pipeline
    python run_pipeline.py --ingest     # Ingestion only
    python run_pipeline.py --transform  # Transformation only
    python run_pipeline.py --refresh    # Full refresh (clears existing data)
"""

import argparse
import sys
from datetime import datetime

# Add src to path
sys.path.insert(0, 'src')

from ingest import run_ingestion
from transform import run_transformations


def main():
    parser = argparse.ArgumentParser(
        description="CMS Hospital Data Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_pipeline.py              Run full pipeline (ingest + transform)
  python run_pipeline.py --refresh    Clear data and run fresh
  python run_pipeline.py --ingest     Run ingestion only
  python run_pipeline.py --transform  Run transformation only
        """
    )
    
    parser.add_argument(
        '--ingest', 
        action='store_true',
        help='Run ingestion step only'
    )
    parser.add_argument(
        '--transform', 
        action='store_true',
        help='Run transformation step only'
    )
    parser.add_argument(
        '--refresh',
        action='store_true',
        help='Full refresh mode (truncates raw data before ingestion)'
    )
    
    args = parser.parse_args()
    
    # Header
    print("\n" + "█" * 60)
    print("  CMS HOSPITAL DATA PIPELINE")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("█" * 60)
    
    # Determine what to run
    run_ingest = args.ingest or (not args.ingest and not args.transform)
    run_transform = args.transform or (not args.ingest and not args.transform)
    
    results = {}
    
    try:
        # Step 1: Ingestion
        if run_ingest:
            print("\n" + "─" * 60)
            print("STEP 1: DATA INGESTION")
            print("─" * 60)
            results['ingestion'] = run_ingestion(full_refresh=args.refresh)
        
        # Step 2: Transformation
        if run_transform:
            print("\n" + "─" * 60)
            print("STEP 2: DATA TRANSFORMATION")
            print("─" * 60)
            results['transformation'] = run_transformations()
        
        # Success
        print("\n" + "█" * 60)
        print("  ✅ PIPELINE COMPLETED SUCCESSFULLY")
        print(f"  Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("█" * 60 + "\n")
        
        # Quick stats
        print("Next steps:")
        print("  1. Open Power BI Desktop")
        print("  2. Get Data → DuckDB (or use ODBC)")
        print("  3. Connect to: data/database.duckdb")
        print("  4. Load tables: final_hospital_directory, final_state_summary")
        print("")
        
        return 0
        
    except Exception as e:
        print("\n" + "█" * 60)
        print(f"  ❌ PIPELINE FAILED: {e}")
        print("█" * 60 + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
