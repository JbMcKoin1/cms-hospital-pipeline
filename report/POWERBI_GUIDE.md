# Power BI Dashboard Guide

## Connecting to the Data

### Option 1: Parquet Files (Easiest)

1. Run the export script:
   ```bash
   python src/export.py
   ```

2. In Power BI Desktop:
   - Get Data → Parquet
   - Navigate to `data/exports/`
   - Select all three files:
     - `final_hospital_directory.parquet`
     - `final_state_summary.parquet`
     - `final_quality_metrics.parquet`

### Option 2: Direct DuckDB Connection

1. Install DuckDB ODBC driver from:
   https://duckdb.org/docs/api/odbc/overview

2. In Power BI Desktop:
   - Get Data → ODBC
   - Select DuckDB DSN
   - Navigate to `data/database.duckdb`

---

## Recommended Visualizations

### Page 1: National Overview

| Visual | Data |
|--------|------|
| **Card** | COUNT of facility_id from final_hospital_directory |
| **Card** | AVERAGE of overall_rating |
| **Map** | State → total_hospitals (from final_state_summary) |
| **Clustered Bar** | ownership_type → COUNT of facilities |
| **Donut** | rating_category distribution |

### Page 2: State Analysis

| Visual | Data |
|--------|------|
| **Table** | final_state_summary (all columns) |
| **Column Chart** | state → avg_rating (Top 10) |
| **Stacked Bar** | state → high_performing_count, below_avg_count |

### Page 3: Quality Deep Dive

| Visual | Data |
|--------|------|
| **Scatter** | X: overall_rating, Y: domains_above_average |
| **Matrix** | Rows: state, Columns: mortality_rating, safety_rating, etc. |
| **Slicer** | hospital_type |

---

## Setting Up Relationships

In Power BI Model view, create these relationships:

```
final_hospital_directory.state → final_state_summary.state
    (Many to One, Single direction)

final_hospital_directory.facility_id → final_quality_metrics.facility_id
    (One to One, Bidirectional)
```

---

## Sample DAX Measures

```dax
// Percentage of High Performing Hospitals
High Performing % = 
DIVIDE(
    COUNTROWS(FILTER(final_hospital_directory, [rating_category] = "High Performing")),
    COUNTROWS(final_hospital_directory)
)

// Average Rating with Formatting
Avg Rating Display = 
FORMAT(AVERAGE(final_hospital_directory[overall_rating]), "0.0") & " ★"

// Hospitals with ER %
ER Coverage % = 
DIVIDE(
    COUNTROWS(FILTER(final_hospital_directory, [has_emergency_services] = TRUE)),
    COUNTROWS(final_hospital_directory)
)
```

---

## Color Scheme Suggestion

| Rating Category | Color |
|-----------------|-------|
| High Performing | #2E7D32 (Green) |
| Average | #FFA726 (Orange) |
| Below Average | #C62828 (Red) |
| Not Rated | #9E9E9E (Gray) |
