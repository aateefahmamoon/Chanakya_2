import pandas as pd
import sqlite3

# Path to your dataset (adjust if different)
csv_path = "indian_gov_schemes_enriched.csv"
db_path = "chanakya.db"

# Load CSV
df = pd.read_csv(csv_path)

# Clean up some column names
df.columns = [c.strip().replace(" ", "_") for c in df.columns]

# Add a 'category' fallback if not already
if "schemeCategory" not in df.columns:
    df["schemeCategory"] = "Uncategorized"

# Connect to SQLite and insert data
conn = sqlite3.connect(db_path)
df.to_sql("schemes", conn, if_exists="replace", index=False)
conn.commit()
conn.close()

print(f"✅ Database created successfully at {db_path} with {len(df)} records.")
