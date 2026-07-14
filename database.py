import sqlite3
from datetime import datetime

DB_NAME = "keys.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Users
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        balance INTEGER DEFAULT 0,
        lifetime_earned INTEGER DEFAULT 0,
        join_date TEXT,
        last_daily TEXT
    )''')
    
    # Referrals
    c.execute('''CREATE TABLE IF NOT EXISTS referrals (
        referrer_id INTEGER,
        referee_id INTEGER,
        points_earned INTEGER,
        timestamp TEXT,
        FOREIGN KEY(referrer_id) REFERENCES users(user_id),
        FOREIGN KEY(referee_id) REFERENCES users(user_id)
    )''')
    
    # Keys (pool of redemption codes)
    c.execute('''CREATE TABLE IF NOT EXISTS keys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE,
        used INTEGER DEFAULT 0,
        used_by INTEGER,
        used_at TEXT
    )''')
    
    # Redemptions
    c.execute('''CREATE TABLE IF NOT EXISTS redemptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        key_id INTEGER,
        points_spent INTEGER,
        timestamp TEXT,
        FOREIGN KEY(user_id) REFERENCES users(user_id),
        FOREIGN KEY(key_id) REFERENCES keys(id)
    )''')
    
    # Transactions (for history)
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount INTEGER,
        type TEXT,
        description TEXT,
        timestamp TEXT
    )''')
    
    conn.commit()
    conn.close()

# ----- User functions -----
def get_user(user_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

def create_user(user_id, username, first_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT OR IGNORE INTO users (user_id, username, first_name, join_date) VALUES (?,?,?,?)",
              (user_id, username, first_name, now))
    conn.commit()
    conn.close()

def update_balance(user_id, amount):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, user_id))
    if amount > 0:
        c.execute("UPDATE users SET lifetime_earned = lifetime_earned + ? WHERE user_id=?", (amount, user_id))
    conn.commit()
    conn.close()

def set_last_daily(user_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("UPDATE users SET last_daily=? WHERE user_id=?", (now, user_id))
    conn.commit()
    conn.close()

def get_last_daily(user_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT last_daily FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

def add_transaction(user_id, amount, typ, desc):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO transactions (user_id, amount, type, description, timestamp) VALUES (?,?,?,?,?)",
              (user_id, amount, typ, desc, now))
    conn.commit()
    conn.close()

def get_transactions(user_id, limit=10):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT amount, type, description, timestamp FROM transactions WHERE user_id=? ORDER BY timestamp DESC LIMIT ?",
              (user_id, limit))
    rows = c.fetchall()
    conn.close()
    return rows

def get_referral_count(user_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (user_id,))
    count = c.fetchone()[0]
    conn.close()
    return count

def add_referral(referrer_id, referee_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO referrals (referrer_id, referee_id, points_earned, timestamp) VALUES (?,?,?,?)",
              (referrer_id, referee_id, REFERRAL_BONUS, now))
    conn.commit()
    conn.close()

# ----- Keys functions -----
def add_key(key):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO keys (key) VALUES (?)", (key,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_unused_key():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, key FROM keys WHERE used=0 LIMIT 1")
    row = c.fetchone()
    conn.close()
    return row  # (id, key) or None

def mark_key_used(key_id, user_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("UPDATE keys SET used=1, used_by=?, used_at=? WHERE id=?", (user_id, now, key_id))
    conn.commit()
    conn.close()

def add_redemption(user_id, key_id, points):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO redemptions (user_id, key_id, points_spent, timestamp) VALUES (?,?,?,?)",
              (user_id, key_id, points, now))
    conn.commit()
    conn.close()

# ----- Admin stats -----
def total_users():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    count = c.fetchone()[0]
    conn.close()
    return count

def total_redeemed():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM redemptions")
    count = c.fetchone()[0]
    conn.close()
    return count

def unused_keys_count():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM keys WHERE used=0")
    count = c.fetchone()[0]
    conn.close()
    return count

def list_unused_keys(limit=20):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT key FROM keys WHERE used=0 LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [r[0] for r in rows]