import sqlite3

conn = sqlite3.connect('patshala.db')
cursor = conn.cursor()
cursor.execute('DELETE FROM users WHERE id = 0')
conn.commit()
conn.close()
print('Deleted corrupted user row.')
