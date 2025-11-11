import sqlite3, os, datetime
from werkzeug.security import generate_password_hash
BASE = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB = os.path.join(DATA_DIR, "safa_pg_premium.db")

conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, mobile TEXT, email TEXT UNIQUE, room_no TEXT, password_hash TEXT, is_admin INTEGER DEFAULT 0)')

c.execute('CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount REAL, txn_id TEXT, status TEXT, payment_date TEXT, next_due_date TEXT, created_at TEXT, note TEXT)')

c.execute('CREATE TABLE IF NOT EXISTS queries (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT, message TEXT, admin_reply TEXT, created_at TEXT, replied_at TEXT)')

c.execute('CREATE TABLE IF NOT EXISTS menu (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, content TEXT)')

c.execute('CREATE TABLE IF NOT EXISTS vacancies (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, count INTEGER, created_at TEXT)')

admin_email = "admin@safa.local"
pw = generate_password_hash("Admin@123")
c.execute("SELECT id FROM users WHERE email=?", (admin_email,))
if not c.fetchone():
    c.execute("INSERT INTO users (name, mobile, email, room_no, password_hash, is_admin) VALUES (?,?,?,?,?,1)",
              ("SAFA Admin", "9999999999", admin_email, "", pw))
    print('Admin created: admin@safa.local / Admin@123')

c.execute("INSERT INTO vacancies (title, count, created_at) VALUES (?,?,?)", ("Single Rooms Available", 6, datetime.datetime.utcnow().isoformat()))
c.execute("INSERT INTO menu (date, content) VALUES (?,?)", (datetime.date.today().isoformat(), "Breakfast: Poha - Lunch: Rice & Curry - Dinner: Chapati & Sabzi"))

conn.commit()
conn.close()
print("DB initialized at", DB)
