import os
import psycopg2
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

c = psycopg2.connect(host='localhost', port=5432, dbname='postgres', user='postgres', password=os.environ.get("PGPASSWORD", ""))
c.autocommit = True
cur = c.cursor()
cur.execute("SELECT datname FROM pg_database")
dbs = [r[0] for r in cur.fetchall()]
print("Databases found:", dbs)
if 'traffic_ai' not in dbs:
    cur.execute("CREATE DATABASE traffic_ai")
    print("Created database: traffic_ai")
else:
    print("traffic_ai already exists")
c.close()
print("Done.")
