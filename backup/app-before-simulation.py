from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, init_db
from functools import wraps
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret")

init_db()

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 8:
            flash("নাম, সঠিক ইমেইল এবং কমপক্ষে ৮ অক্ষরের পাসওয়ার্ড দিন।")
            return redirect(url_for("register"))

        conn = get_db()
        try:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password))
            )
            conn.commit()
            session["user_id"] = cursor.lastrowid
            session["user_name"] = name
            return redirect(url_for("dashboard"))
        except Exception:
            flash("এই ইমেইল দিয়ে আগে অ্যাকাউন্ট তৈরি করা হয়েছে।")
            return redirect(url_for("register"))
        finally:
            conn.close()

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user and user["password_hash"] and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            conn.execute(
                "INSERT INTO login_events (user_id, event) VALUES (?, ?)",
                (user["id"], "login")
            )
            conn.commit()
            conn.close()
            return redirect(url_for("dashboard"))

        conn.close()
        flash("ইমেইল অথবা পাসওয়ার্ড সঠিক নয়।")

    return render_template("login.html")


COURSES = {
    "cyber-security": "সাইবার নিরাপত্তা",
    "ethical-hacking": "এথিক্যাল হ্যাকিং",
    "linux": "লিনাক্স",
    "networking": "নেটওয়ার্কিং",
    "web-design": "ওয়েবসাইট ডিজাইন",
    "web-development": "ওয়েব ডেভেলপমেন্ট",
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
@login_required
def course(slug):
    if slug not in COURSES:
        return "Course not found", 404

    from urllib.parse import quote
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
