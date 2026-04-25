# Report Setup

## Saving the Power BI Project (.pbip) here

1. Open Power BI Desktop and build your report
2. **File → Save As** — change the file type to **Power BI Project (.pbip)**
3. Save into **this folder** (`report/`)

Power BI will create two folders alongside the `.pbip` file:

```
report/
├── CMS Hospital Report.pbip          ← entry point
├── CMS Hospital Report.Dataset/      ← semantic model (JSON)
│   ├── definition.pbidataset
│   ├── model.bim
│   └── .platform
└── CMS Hospital Report.Report/       ← report pages (JSON)
    ├── definition.pbir
    ├── pages/
    └── .platform
```

All of these files are text/JSON and should be committed to git.

---

## Data source paths

The report connects directly to the Parquet files in `pipeline/data/exports/`.
The absolute paths are stored in the SemanticModel's M queries.

If you move the repo to a different location, update the source paths in
**Transform Data → Advanced Editor** for each of the three tables:

```
pipeline\data\exports\final_hospital_directory.parquet
pipeline\data\exports\final_state_summary.parquet
pipeline\data\exports\final_quality_metrics.parquet
```

---

## Relationships to create (Model view)

| From | To | Cardinality |
|---|---|---|
| `final_hospital_directory.facility_id` | `final_quality_metrics.facility_id` | One-to-One, Bidirectional |
| `final_hospital_directory.state` | `final_state_summary.state` | Many-to-One, Single direction |

See `POWERBI_GUIDE.md` for recommended visuals and DAX measures.
