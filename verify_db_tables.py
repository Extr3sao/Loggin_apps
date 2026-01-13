
import sqlite3
from pathlib import Path

db_path = Path("test_coverage.db")
if not db_path.exists():
    print("DB does not exist")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = [row[0] for row in cursor.fetchall()]
print(f"Tables: {tables}")

expected = ['executions', 'test_results', 'node_coverage', 'node_attempts']
missing = [t for t in expected if t not in tables]

if missing:
    print(f"MISSING TABLES: {missing}")
    exit(1)
else:
    print("ALL TABLES PRESENT")

conn.close()
