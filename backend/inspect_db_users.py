import sqlite3

conn = sqlite3.connect('patshala.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

cursor.execute('PRAGMA table_info(users)')
print('COLUMNS:')
for c in cursor.fetchall():
    print(dict(c))

cursor.execute('SELECT * FROM users')
print('\nROWS:')
for r in cursor.fetchall():
    print(dict(r))

conn.close()
