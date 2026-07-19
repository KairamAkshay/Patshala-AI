import sqlite3

conn = sqlite3.connect('patshala.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

cursor.execute('PRAGMA table_info(courses)')
cols = cursor.fetchall()
print("COLUMNS:")
for c in cols:
    print(dict(c))

cursor.execute('SELECT * FROM courses')
rows = cursor.fetchall()
print("\nROWS:")
for r in rows:
    print(dict(r))

conn.close()
