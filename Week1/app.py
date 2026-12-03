"""NumaLogi learning portal — Flask + MariaDB backend."""
import os
import re
import secrets
import json

import pymysql
import pymysql.cursors
from flask import Flask, g, redirect, render_template, request, session, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from quiz import TOPICS, add_choices, make_questions, normalize

APP_NAME = "NumaLogi"
TAGLINE = "A hands-on space for digital logic and number systems."
PROFESSOR_CODE = os.environ.get("PROFESSOR_CODE", "TUP-ACTS-PROF")
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_USER = os.environ.get("DB_USER", "bitgate_user")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "Melody123")
DB_NAME = os.environ.get("DB_NAME", "bitgate")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")


def connect(database=DB_NAME):
    return pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD,
        database=database, charset="utf8mb4", autocommit=False,
        cursorclass=pymysql.cursors.DictCursor, connect_timeout=5,
    )


def db():
    if "db" not in g:
        g.db = connect()
    return g.db


def query_one(sql, args=()):
    with db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    """Create the application table; the database itself is created by schema.sql."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                email VARCHAR(255) NOT NULL UNIQUE,
                student_number VARCHAR(12) NULL,
                password_hash VARCHAR(255) NOT NULL,
                role ENUM('student','professor') NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uq_users_student_number (student_number)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            cur.execute("SHOW COLUMNS FROM users LIKE 'student_number'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE users ADD COLUMN student_number VARCHAR(12) NULL")
            cur.execute("SHOW INDEX FROM users WHERE Key_name='uq_users_student_number'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE users ADD UNIQUE KEY uq_users_student_number (student_number)")
            cur.execute("""CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                quiz_type VARCHAR(16) NOT NULL,
                set_code CHAR(1) NOT NULL,
                questions_json LONGTEXT NOT NULL,
                answers_json LONGTEXT NULL,
                score INT NULL,
                total INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                submitted_at TIMESTAMP NULL DEFAULT NULL,
                INDEX (user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf", "")
        expected = session.get("csrf", "")
        if not sent or not expected or not secrets.compare_digest(sent, expected):
            return "Your form session has expired. Please go back, refresh, and try again.", 400


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STUDENT_NUMBER_RE = re.compile(r"^TUPC-[0-9]{2}-[0-9]{4}$")


def role_from_request():
    return "professor" if request.values.get("mode") == "professor" else "student"


@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    role = role_from_request()
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        student_number = request.form.get("student_number", "").strip().upper()
        row = query_one("SELECT * FROM users WHERE email=%s AND role=%s", (email, role))
        if row and check_password_hash(row["password_hash"], password):
            if role == "student":
                if not STUDENT_NUMBER_RE.fullmatch(student_number):
                    flash("Enter your student number in the format TUPC-12-3456.", "error")
                    return render_template("auth.html", page="login", role=role)
                if row["student_number"] and row["student_number"] != student_number:
                    flash("The student number does not match this account.", "error")
                    return render_template("auth.html", page="login", role=role)
                if row["student_number"] is None:
                    try:
                        with db().cursor() as cur:
                            cur.execute("""UPDATE users SET student_number=%s
                                WHERE id=%s AND student_number IS NULL""", (student_number, row["id"]))
                            if not cur.rowcount:
                                cur.execute("SELECT student_number FROM users WHERE id=%s FOR UPDATE", (row["id"],))
                                if cur.fetchone()["student_number"] != student_number:
                                    db().rollback()
                                    flash("The student number does not match this account.", "error")
                                    return render_template("auth.html", page="login", role=role)
                        db().commit()
                    except pymysql.err.IntegrityError:
                        db().rollback()
                        flash("That student number is already registered to another account.", "error")
                        return render_template("auth.html", page="login", role=role)
            session.clear()
            session["user"] = row["email"]
            session["role"] = row["role"]
            session["csrf"] = secrets.token_hex(24)
            return redirect(url_for("dashboard"))
        flash("Those details did not match an account. Check your email and password, then try again.", "error")
    return render_template("auth.html", page="login", role=role)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    role = role_from_request()
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        student_number = request.form.get("student_number", "").strip().upper()
        error = None
        if not EMAIL_RE.match(email):
            error = "Enter a valid email address so we can identify your account."
        elif role == "student" and not STUDENT_NUMBER_RE.fullmatch(student_number):
            error = "Enter your student number in the format TUPC-12-3456."
        elif len(password) < 8:
            error = "Choose a password with at least 8 characters."
        elif len(password) > 1024:
            error = "Please choose a shorter password."
        elif password != confirm:
            error = "Your passwords do not match. Please enter them again."
        elif role == "professor" and request.form.get("code", "") != PROFESSOR_CODE:
            error = "The professor access code is incorrect. Please check with your instructor."
        if not error:
            try:
                with db().cursor() as cur:
                    cur.execute(
                        "INSERT INTO users(email,student_number,password_hash,role) VALUES(%s,%s,%s,%s)",
                        (email, student_number if role == "student" else None,
                         generate_password_hash(password), role),
                    )
                db().commit()
                flash("Your account is ready. Sign in to begin exploring NumaLogi.", "success")
                return redirect(url_for("login", **({"mode": "professor"} if role == "professor" else {})))
            except pymysql.err.IntegrityError:
                db().rollback()
                if role == "student" and query_one("SELECT id FROM users WHERE student_number=%s", (student_number,)):
                    error = "That student number is already registered to another account."
                else:
                    error = "An account with that email already exists. Try signing in instead."
            except Exception:
                db().rollback()
                app.logger.exception("Account creation failed")
                error = "We couldn't create your account right now. Please try again in a moment."
        flash(error, "error")
    return render_template("auth.html", page="signup", role=role)


@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    completed = {}
    student_number = None
    if session.get("role") == "student":
        with db().cursor() as cur:
            cur.execute("SELECT student_number FROM users WHERE email=%s AND role='student'", (session["user"],))
            student = cur.fetchone()
            if not student or not student["student_number"]:
                session.clear()
                return redirect(url_for("login"))
            student_number = student["student_number"]
            cur.execute("""SELECT a.id, a.quiz_type, a.score, a.total FROM quiz_attempts a JOIN users u ON u.id=a.user_id
                WHERE u.email=%s AND u.role='student' AND a.submitted_at IS NOT NULL
                ORDER BY a.id""", (session["user"],))
            completed = {row["quiz_type"]: row for row in cur.fetchall()}
    return render_template("dashboard.html", completed=completed, student_number=student_number)


@app.route("/quiz/start/<kind>", methods=["POST"])
def start_quiz(kind):
    if session.get("role") != "student":
        return redirect(url_for("dashboard"))
    if kind not in TOPICS:
        return "Unknown quiz", 404
    student = query_one("SELECT id, student_number FROM users WHERE email=%s AND role='student'", (session["user"],))
    if not student or not student["student_number"]:
        session.clear()
        return redirect(url_for("login"))
    with db().cursor() as cur:
        cur.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (student["id"],))
        cur.execute("""SELECT id, submitted_at FROM quiz_attempts
            WHERE user_id=%s AND quiz_type=%s ORDER BY submitted_at IS NULL, id DESC LIMIT 1 FOR UPDATE""",
            (student["id"], kind))
        existing = cur.fetchone()
        if existing:
            db().rollback()
            return redirect(url_for("quiz_attempt", attempt_id=existing["id"]))
        set_code = secrets.choice("ABC")
        questions = make_questions(kind, set_code)
        cur.execute("""INSERT INTO quiz_attempts
            (user_id, quiz_type, set_code, questions_json, total)
            VALUES (%s, %s, %s, %s, %s)""",
            (student["id"], kind, set_code, json.dumps(questions), len(questions)))
        attempt_id = cur.lastrowid
    db().commit()
    return redirect(url_for("quiz_attempt", attempt_id=attempt_id))


@app.route("/quiz/<int:attempt_id>", methods=["GET", "POST"])
def quiz_attempt(attempt_id):
    if session.get("role") != "student":
        return redirect(url_for("dashboard"))
    student = query_one("SELECT id, student_number FROM users WHERE email=%s AND role='student'", (session["user"],))
    if not student or not student["student_number"]:
        session.clear()
        return redirect(url_for("login"))
    if request.method == "POST":
        try:
            with db().cursor() as cur:
                cur.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (student["id"],))
                cur.execute("""SELECT * FROM quiz_attempts WHERE id=%s AND user_id=%s FOR UPDATE""",
                            (attempt_id, student["id"]))
                attempt = cur.fetchone()
                if not attempt:
                    db().rollback()
                    return "Quiz not found", 404
                if attempt["submitted_at"] is not None:
                    db().rollback()
                    return redirect(url_for("quiz_attempt", attempt_id=attempt_id))
                cur.execute("""SELECT id FROM quiz_attempts WHERE user_id=%s AND quiz_type=%s
                    AND submitted_at IS NOT NULL ORDER BY id DESC LIMIT 1 FOR UPDATE""",
                    (student["id"], attempt["quiz_type"]))
                completed = cur.fetchone()
                if completed:
                    db().rollback()
                    return redirect(url_for("quiz_attempt", attempt_id=completed["id"]))
                questions = add_choices(json.loads(attempt["questions_json"]), f"attempt:{attempt_id}")
                answers = [request.form.get(f"answer_{index}", "").strip()[:100]
                           for index in range(len(questions))]
                answers = [answer if answer in item["choices"] else ""
                           for answer, item in zip(answers, questions)]
                score = sum(normalize(answer) == normalize(item["answer"])
                            for answer, item in zip(answers, questions))
                cur.execute("""UPDATE quiz_attempts SET answers_json=%s, score=%s,
                    submitted_at=CURRENT_TIMESTAMP WHERE id=%s""",
                    (json.dumps(answers), score, attempt_id))
            db().commit()
        except Exception:
            db().rollback()
            raise
        return redirect(url_for("quiz_attempt", attempt_id=attempt_id))
    attempt = query_one("SELECT * FROM quiz_attempts WHERE id=%s AND user_id=%s",
                        (attempt_id, student["id"]))
    if not attempt:
        return "Quiz not found", 404
    if attempt["submitted_at"] is None:
        completed = query_one("""SELECT id FROM quiz_attempts WHERE user_id=%s AND quiz_type=%s
            AND submitted_at IS NOT NULL ORDER BY id DESC LIMIT 1""",
            (student["id"], attempt["quiz_type"]))
        if completed:
            return redirect(url_for("quiz_attempt", attempt_id=completed["id"]))
    questions = add_choices(json.loads(attempt["questions_json"]), f"attempt:{attempt_id}")
    answers = json.loads(attempt["answers_json"]) if attempt["answers_json"] else None
    return render_template("quiz.html", attempt=attempt,
                           questions=questions, answers=answers,
                           correct=[normalize(answer) == normalize(item["answer"])
                                    for answer, item in zip(answers, questions)] if answers else None,
                           title=TOPICS[attempt["quiz_type"]][0])


@app.route("/professor/results")
def professor_results():
    if session.get("role") != "professor":
        return redirect(url_for("dashboard"))
    with db().cursor() as cur:
        cur.execute("""SELECT a.id, u.email, u.student_number, a.quiz_type, a.set_code, a.score,
            a.total, a.submitted_at FROM quiz_attempts a JOIN users u ON u.id=a.user_id
            WHERE a.submitted_at IS NOT NULL ORDER BY a.submitted_at DESC, a.id DESC""")
        attempts = cur.fetchall()
    return render_template("professor_results.html", attempts=attempts, topics=TOPICS)


@app.route("/professor/results/<int:attempt_id>")
def professor_result(attempt_id):
    if session.get("role") != "professor":
        return redirect(url_for("dashboard"))
    attempt = query_one("""SELECT a.*, u.email, u.student_number FROM quiz_attempts a
        JOIN users u ON u.id=a.user_id WHERE a.id=%s AND a.submitted_at IS NOT NULL""", (attempt_id,))
    if not attempt:
        return "Result not found", 404
    questions = json.loads(attempt["questions_json"])
    answers = json.loads(attempt["answers_json"])
    correct = [normalize(answer) == normalize(item["answer"])
               for answer, item in zip(answers, questions)]
    breakdown = {}
    for item, passed in zip(questions, correct):
        topic = item["topic"]
        if topic not in breakdown:
            breakdown[topic] = {"label": TOPICS[topic][0], "correct": 0, "total": 0}
        breakdown[topic]["total"] += 1
        breakdown[topic]["correct"] += passed
    return render_template("professor_result.html", attempt=attempt,
                           questions=questions, answers=answers, correct=correct,
                           breakdown=breakdown.values(), title=TOPICS[attempt["quiz_type"]][0])


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("landing"))


app.jinja_env.globals.update(app_name=APP_NAME, tagline=TAGLINE)

if __name__ == "__main__":
    try:
        init_db()
    except pymysql.err.OperationalError as exc:
        raise SystemExit(
            "Cannot connect to MariaDB. Start MariaDB, run schema.sql using an administrator "
            "account, then verify DB_HOST, DB_PORT, DB_USER, DB_PASSWORD and DB_NAME.\n"
            f"Database details: {exc}"
        )
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
