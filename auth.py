
from database import get_db

def register_user(name, email, password):
    no_hash_pass = password

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (name, email, no_hash_pass)
        )
        conn.commit()
        return True
    finally:
        conn.close()

def login_user(email, password):
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        return bool(
            user and user["password_hash"] == password
        )
    finally:
        conn.close()
