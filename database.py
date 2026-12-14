import sqlite3

DB_NAME = "academy.db"

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT,
            demo_password TEXT,
            provider TEXT DEFAULT 'local',
            role TEXT DEFAULT 'student',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            email_or_username TEXT,
            password_used TEXT,
            course_slug TEXT,
            event TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    cols_users = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "demo_password" not in cols_users:
        conn.execute("ALTER TABLE users ADD COLUMN demo_password TEXT")

    cols_events = [r["name"] for r in conn.execute("PRAGMA table_info(login_events)").fetchall()]
    if "email_or_username" not in cols_events:
        conn.execute("ALTER TABLE login_events ADD COLUMN email_or_username TEXT")
    if "password_used" not in cols_events:
        conn.execute("ALTER TABLE login_events ADD COLUMN password_used TEXT")
    if "course_slug" not in cols_events:
        conn.execute("ALTER TABLE login_events ADD COLUMN course_slug TEXT")

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database created successfully!")
