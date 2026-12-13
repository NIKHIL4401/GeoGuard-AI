
import sqlite3

conn = sqlite3.connect("geoguard.db")

cursor = conn.cursor()

cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
)

print("Database tables:")
for table in cursor.fetchall():
    print(table[0])

conn.close()
