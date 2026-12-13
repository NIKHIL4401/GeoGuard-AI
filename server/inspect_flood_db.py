
import sqlite3

conn = sqlite3.connect("geoguard.db")
cursor = conn.cursor()

print("FLOOD TABLE STRUCTURE")

cursor.execute("PRAGMA table_info(flood_assessments)")

for column in cursor.fetchall():
    print(column)

print("\nTOTAL FLOOD RECORDS")

cursor.execute("SELECT COUNT(*) FROM flood_assessments")
print(cursor.fetchone()[0])

print("\nSAMPLE FLOOD RECORDS")

cursor.execute("SELECT * FROM flood_assessments LIMIT 3")

for row in cursor.fetchall():
    print(row)

conn.close()
