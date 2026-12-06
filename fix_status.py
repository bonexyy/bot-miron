import sqlite3

c = sqlite3.connect("data/bot.db")
print("before:", c.execute("SELECT status, COUNT(*) FROM riddles GROUP BY status").fetchall())

cur = c.execute("UPDATE riddles SET status = 'approved' WHERE status = 'pending'")
c.commit()
print("updated:", cur.rowcount)

print("after:", c.execute("SELECT status, COUNT(*) FROM riddles GROUP BY status").fetchall())
