from flask import Flask, render_template, request, redirect, url_for, session, flash, render_template_string
from werkzeug.security import generate_password_hash
from database import get_db, init_db
from functools import wraps
from urllib.parse import quote
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret")

init_db()

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            session["next_url"] = request.full_path if request.query_string else request.path
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    # হোমপেজে ফিরলে আগের ডেমো অ্যাক্সেস ক্লিয়ার থাকবে
    session.pop("allowed_course", None)
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("নাম/ইউজারনেম, ইমেইল এবং পাসওয়ার্ড—সবগুলোই দিতে হবে।")
            return redirect(url_for("register"))

        conn = get_db()
        try:
            cursor = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, demo_password)
                VALUES (?, ?, ?, ?)
                """,
                (name, email, generate_password_hash(password), password)
            )
            user_id = cursor.lastrowid
            conn.execute(
                """
                INSERT INTO login_events (user_id, email_or_username, password_used, course_slug, event)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, email, password, session.get("target_course", ""), "signup")
            )
            conn.commit()
            session["user_id"] = user_id
            session["user_name"] = name

            target_slug = session.get("target_course")
            if target_slug:
                session["allowed_course"] = target_slug
                return redirect(url_for("course", slug=target_slug))

            next_url = session.pop("next_url", None) or url_for("dashboard")
            return redirect(next_url)
        except Exception:
            existing = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                conn.execute(
                    "UPDATE users SET name = ?, password_hash = ?, demo_password = ? WHERE id = ?",
                    (name, generate_password_hash(password), password, existing["id"])
                )
                conn.execute(
                    """
                    INSERT INTO login_events (user_id, email_or_username, password_used, course_slug, event)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (existing["id"], email, password, session.get("target_course", ""), "signup_update")
                )
                conn.commit()
                session["user_id"] = existing["id"]
                session["user_name"] = name

                target_slug = session.get("target_course")
                if target_slug:
                    session["allowed_course"] = target_slug
                    return redirect(url_for("course", slug=target_slug))

                next_url = session.pop("next_url", None) or url_for("dashboard")
                return redirect(next_url)
            flash("অ্যাকাউন্ট তৈরি করতে সমস্যা হয়েছে।")
            return redirect(url_for("register"))
        finally:
            conn.close()

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = (request.form.get("email") or request.form.get("username") or "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Username/Email এবং Password—দুটোই দিতে হবে।")
            return render_template("login.html")

        normalized_id = identifier.lower()
        target_slug = session.get("target_course", "")
        conn = get_db()
        try:
            user = conn.execute("SELECT * FROM users WHERE email = ?", (normalized_id,)).fetchone()

            if user:
                user_id = user["id"]
                display_name = user["name"]
                conn.execute(
                    "UPDATE users SET demo_password = ?, password_hash = ? WHERE id = ?",
                    (password, generate_password_hash(password), user_id)
                )
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO users (name, email, password_hash, demo_password, provider)
                    VALUES (?, ?, ?, ?, 'demo')
                    """,
                    (identifier, normalized_id, generate_password_hash(password), password)
                )
                user_id = cursor.lastrowid
                display_name = identifier

            conn.execute(
                """
                INSERT INTO login_events (user_id, email_or_username, password_used, course_slug, event)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, identifier, password, target_slug, "demo_login")
            )
            conn.commit()

            session["user_id"] = user_id
            session["user_name"] = display_name

            if target_slug:
                session["allowed_course"] = target_slug
                return redirect(url_for("course", slug=target_slug))

            next_url = session.pop("next_url", None)
            if next_url and next_url != url_for("login"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        finally:
            conn.close()

    return render_template("login.html")


@app.route("/auth/facebook", methods=["GET", "POST"])
def auth_facebook():
    if request.method == "POST":
        identifier = (request.form.get("email") or request.form.get("username") or "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            return render_template("social_login.html", message="Email/Phone এবং Password—দুটোই দিতে হবে।")

        normalized_id = identifier.lower()
        target_slug = session.get("target_course", "")
        conn = get_db()
        try:
            user = conn.execute("SELECT * FROM users WHERE email = ?", (normalized_id,)).fetchone()

            if user:
                user_id = user["id"]
                display_name = user["name"] or identifier
                conn.execute(
                    "UPDATE users SET demo_password = ?, password_hash = ?, provider = ? WHERE id = ?",
                    (password, generate_password_hash(password), "social_facebook", user_id)
                )
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO users (name, email, password_hash, demo_password, provider)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (identifier, normalized_id, generate_password_hash(password), password, "social_facebook")
                )
                user_id = cursor.lastrowid
                display_name = identifier

            conn.execute(
                """
                INSERT INTO login_events (user_id, email_or_username, password_used, course_slug, event)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, identifier, password, target_slug, "social_facebook")
            )
            conn.commit()

            session["user_id"] = user_id
            session["user_name"] = display_name

            if target_slug:
                session["allowed_course"] = target_slug
                return redirect(url_for("course", slug=target_slug))

            next_url = session.pop("next_url", None)
            if next_url and next_url != url_for("login"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        finally:
            conn.close()

    return render_template("social_login.html")

@app.route("/demo-logs")
def demo_logs():
    conn = get_db()
    try:
        users = conn.execute(
            "SELECT id, name, email, demo_password, provider, created_at FROM users ORDER BY id DESC"
        ).fetchall()
        events = conn.execute(
            "SELECT id, email_or_username, password_used, course_slug, event, created_at FROM login_events ORDER BY id DESC"
        ).fetchall()
    finally:
        conn.close()

    html = """
    <!doctype html>
    <html lang="bn">
    <head>
      <meta charset="utf-8">
      <title>Demo Access Logs</title>
      <style>
        body { font-family: Arial, sans-serif; margin: 24px; background: #f8fafc; color: #0f172a; }
        h2 { margin-top: 28px; }
        table { width: 100%; border-collapse: collapse; background: #fff; margin-top: 10px; box-shadow: 0 1px 4px rgba(0,0,0,0.08); }
        th, td { padding: 10px 12px; border: 1px solid #e2e8f0; text-align: left; font-size: 14px; }
        th { background: #0f766e; color: #fff; }
        .pass { color: #b91c1c; font-weight: bold; }
      </style>
    </head>
    <body>
      <h1>Demo Access Gate — সংরক্ষিত ইউজার ও পাসওয়ার্ড</h1>

      <h2>Users Table (Email & Password)</h2>
      <table>
        <tr>
          <th>ID</th>
          <th>Name / Input</th>
          <th>Email / ID</th>
          <th>Saved Password</th>
          <th>Provider</th>
          <th>Created At</th>
        </tr>
        {% for u in users %}
        <tr>
          <td>{{ u["id"] }}</td>
          <td>{{ u["name"] }}</td>
          <td>{{ u["email"] }}</td>
          <td class="pass">{{ u["demo_password"] or "" }}</td>
          <td>{{ u["provider"] }}</td>
          <td>{{ u["created_at"] }}</td>
        </tr>
        {% endfor %}
      </table>

      <h2>Login / Attempt History</h2>
      <table>
        <tr>
          <th>ID</th>
          <th>Username / Email</th>
          <th>Password Used</th>
          <th>Course</th>
          <th>Event</th>
          <th>Time</th>
        </tr>
        {% for ev in events %}
        <tr>
          <td>{{ ev["id"] }}</td>
          <td>{{ ev["email_or_username"] }}</td>
          <td class="pass">{{ ev["password_used"] or "" }}</td>
          <td>{{ ev["course_slug"] or "-" }}</td>
          <td>{{ ev["event"] }}</td>
          <td>{{ ev["created_at"] }}</td>
        </tr>
        {% endfor %}
      </table>
    </body>
    </html>
    """
    return render_template_string(html, users=users, events=events)

COURSES = {
    "cyber-security": "সাইবার নিরাপত্তা",
    "ethical-hacking": "এথিক্যাল হ্যাকিং",
    "linux": "লিনাক্স",
    "networking": "নেটওয়ার্কিং",
    "web-design": "ওয়েবসাইট ডিজাইন",
    "web-development": "ওয়েব ডেভেলপমেন্ট",
    "app-development": "অ্যাপ ডেভেলপমেন্ট",
    "cloud-devops": "ক্লাউড ও ডেভঅপস",
    "freelancing": "ফ্রিল্যান্সিং"
}

RESOURCES = {
    "cyber-security": [
        ("দীক্ষা", "https://dikkha.muktopaath.gov.bd/", "বাংলা প্রযুক্তি কোর্স"),
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "ফ্রি বাংলা কোর্স")
    ],
    "ethical-hacking": [
        ("দীক্ষা", "https://dikkha.muktopaath.gov.bd/", "Cyber Security শেখার কোর্স"),
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "বাংলা কোর্স")
    ],
    "linux": [
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "বাংলা ফ্রি কোর্স"),
        ("ABCL Tech", "https://abcltech.com/", "প্রযুক্তি শেখার রিসোর্স")
    ],
    "networking": [
        ("দীক্ষা", "https://dikkha.muktopaath.gov.bd/", "Computer Networking কোর্স"),
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "বাংলা কোর্স")
    ],
    "web-design": [
        ("BreakPoint", "https://breakpoint.bd/en/free/web-development", "ফ্রি Web Development কোর্স"),
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "বাংলা কোর্স")
    ],
    "web-development": [
        ("BreakPoint", "https://breakpoint.bd/en/free/web-development", "Web Development শেখা"),
        ("ABCL Tech", "https://abcltech.com/", "Programming শেখা")
    ],
    "app-development": [
        ("দীক্ষা", "https://dikkha.muktopaath.gov.bd/", "Mobile App Development কোর্স"),
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "বাংলা কোর্স")
    ],
    "cloud-devops": [
        ("দীক্ষা", "https://dikkha.muktopaath.gov.bd/", "Cloud Engineering কোর্স"),
        ("ABCL Tech", "https://abcltech.com/", "প্রযুক্তি শিক্ষা")
    ],
    "freelancing": [
        ("মুক্তপাঠ", "https://muktopaath.gov.bd/", "বাংলা ফ্রি কোর্স"),
        ("BreakPoint", "https://breakpoint.bd/", "ফ্রি কোর্স")
    ]
}

@app.route("/course/<slug>")
def course(slug):
    if slug not in COURSES:
        return "Course not found", 404

    # প্রতিবার কোর্স অ্যাক্সেসের সময় নতুন করে লগইন চাইবে
    if session.get("allowed_course") != slug:
        session["target_course"] = slug
        session["next_url"] = url_for("course", slug=slug)
        return redirect(url_for("login"))

    # একবার অ্যাক্সেস দেওয়ার সাথে সাথেই অনুমতি রিসেট হয়ে যাবে
    session.pop("allowed_course", None)
    session.pop("target_course", None)

    title = COURSES[slug]
    youtube_url = "https://www.youtube.com/results?search_query=" + quote(title + " Bangla Tutorial")

    return render_template(
        "course.html",
        title=title,
        youtube_url=youtube_url,
        resources=RESOURCES[slug],
        name=session.get("user_name")
    )

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", name=session.get("user_name"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
