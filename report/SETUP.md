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

## Parameterizing the data path

So the report works on any machine, set up a query parameter for the repo root
instead of hardcoding an absolute path.

In Power BI Desktop:
1. **Transform Data → Manage Parameters → New Parameter**
   - Name: `RepoRoot`
   - Type: Text
   - Current Value: `C:\path\to\your\cms-hospital-pipeline` (your local clone path)

2. Edit each table's source in Power Query to use the parameter:

```
// final_hospital_directory
Source = Parquet.Document(
    File.Contents(RepoRoot & "\pipeline\data\exports\final_hospital_directory.parquet")
)

// final_state_summary
Source = Parquet.Document(
    File.Contents(RepoRoot & "\pipeline\data\exports\final_state_summary.parquet")
)

// final_quality_metrics
Source = Parquet.Document(
    File.Contents(RepoRoot & "\pipeline\data\exports\final_quality_metrics.parquet")
)
```

The `RepoRoot` value is stored in `.pbi/localSettings.json` which is gitignored,
so each developer sets their own path without it affecting others.

---

## Relationships to create (Model view)

| From | To | Cardinality |
|---|---|---|
| `final_hospital_directory.facility_id` | `final_quality_metrics.facility_id` | One-to-One, Bidirectional |
| `final_hospital_directory.state` | `final_state_summary.state` | Many-to-One, Single direction |

See `POWERBI_GUIDE.md` for recommended visuals and DAX measures.
