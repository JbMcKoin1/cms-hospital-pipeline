# diagnose.py — Run this in your project folder
import duckdb

conn = duckdb.connect('data/database.duckdb')

print("=== TABLE ROW COUNTS ===")
for table in ['raw_hospital_info', 'raw_quality_ratings', 'staging_hospitals', 'staging_quality_ratings', 'final_hospital_directory', 'final_state_summary']:
    try:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count:,}")
    except:
        print(f"{table}: TABLE NOT FOUND")

print("\n=== RAW HOSPITAL JSON FIELDS (first record) ===")
result = conn.execute("SELECT record_data FROM raw_hospital_info LIMIT 1").fetchone()
if result:
    import json
    data = json.loads(result[0])
    for key in sorted(data.keys()):
        print(f"  {key}: {repr(data[key])[:60]}")

print("\n=== RAW QUALITY JSON FIELDS (first record) ===")
result = conn.execute("SELECT record_data FROM raw_quality_ratings LIMIT 1").fetchone()
if result:
    import json
    data = json.loads(result[0])
    for key in sorted(data.keys()):
        print(f"  {key}: {repr(data[key])[:60]}")

conn.close()