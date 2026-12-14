
from flask import Flask, request, jsonify, send_from_directory
import sqlite3
from datetime import datetime, timedelta

app = Flask(__name__)

DATABASE = "lab_management.db"
TIMEOUT_SECONDS = 90


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            reg TEXT NOT NULL,
            dept TEXT NOT NULL,
            year TEXT NOT NULL,
            computer TEXT NOT NULL,
            login_time TEXT NOT NULL,
            logout_time TEXT,
            status TEXT DEFAULT 'Active'
        )
    """)

    # Existing database migration
    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(students)"
        ).fetchall()
    ]

    if "last_seen" not in columns:
        conn.execute(
            "ALTER TABLE students ADD COLUMN last_seen TEXT"
        )

    conn.commit()
    conn.close()


def update_inactive_students(conn):
    cutoff = (
        datetime.now() -
        timedelta(seconds=TIMEOUT_SECONDS)
    ).strftime("%Y-%m-%d %H:%M:%S")

    conn.execute("""
        UPDATE students
        SET status = 'Logged Out',
            logout_time = ?
        WHERE status = 'Active'
        AND (
            last_seen IS NULL
            OR last_seen < ?
        )
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        cutoff
    ))


# Student Login Page
@app.route("/")
def home():
    return send_from_directory(".", "index.html")


# Student Dashboard
@app.route("/dashboard.html")
def dashboard():
    return send_from_directory(".", "dashboard.html")


# Principal Dashboard
@app.route("/principal.html")
def principal():
    print("Principal Dashboard Opened!")
    return send_from_directory(".", "principal.html")


# Student Login API
@app.route("/api/login", methods=["POST"])
def student_login():

    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    reg = str(data.get("reg", "")).strip()
    dept = str(data.get("dept", "")).strip()
    year = str(data.get("year", "")).strip()
    computer = str(
        data.get("computer", "LAB-01")
    ).strip()

    if not all([name, reg, dept, year, computer]):
        return jsonify({
            "success": False,
            "message": "Please enter all details"
        }), 400

    now = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn = get_db()

    update_inactive_students(conn)

    # Prevent duplicate active sessions on same computer
    existing = conn.execute("""
        SELECT id FROM students
        WHERE computer = ?
        AND status = 'Active'
    """, (computer,)).fetchone()

    if existing:
        conn.close()

        return jsonify({
            "success": False,
            "message": "This computer is already in use"
        }), 409

    cursor = conn.execute("""
        INSERT INTO students
        (name, reg, dept, year, computer,
         login_time, last_seen, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Active')
    """, (
        name, reg, dept, year,
        computer, now, now
    ))

    student_id = cursor.lastrowid

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Student Login Successful",
        "student_id": student_id,
        "name": name,
        "reg": reg,
        "dept": dept,
        "year": year,
        "computer": computer,
        "login_time": now
    })


# Student Heartbeat API
@app.route("/api/heartbeat", methods=["POST"])
def heartbeat():

    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Student ID required"
        }), 400

    conn = get_db()

    now = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor = conn.execute("""
        UPDATE students
        SET last_seen = ?
        WHERE id = ? AND status = 'Active'
    """, (now, student_id))

    conn.commit()
    updated = cursor.rowcount
    conn.close()

    return jsonify({
        "success": updated == 1
    })


# Student Logout API
@app.route("/api/logout", methods=["POST"])
def student_logout():

    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")

    if not student_id:
        return jsonify({
            "success": False,
            "message": "Student ID required"
        }), 400

    conn = get_db()

    now = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor = conn.execute("""
        UPDATE students
        SET status = 'Logged Out',
            logout_time = ?
        WHERE id = ? AND status = 'Active'
    """, (now, student_id))

    conn.commit()
    updated = cursor.rowcount
    conn.close()

    return jsonify({
        "success": updated == 1,
        "message": "Logout Successful"
    })


# Principal Live Monitoring API
@app.route("/api/active-students")
def active_students():

    conn = get_db()

    update_inactive_students(conn)

    students = conn.execute("""
        SELECT id, name, reg, dept, year,
               computer, login_time, status
        FROM students
        WHERE status = 'Active'
        ORDER BY id DESC
    """).fetchall()

    result = [dict(s) for s in students]

    conn.commit()
    conn.close()

    return jsonify(result)


# Server Status
@app.route("/api/server-status")
def server_status():
    return jsonify({
        "success": True,
        "message": "Smart Lab Server Running"
    })


if __name__ == "__main__":

    create_database()

    print("--------------------------------")
    print("Smart Computer Lab System Started")
    print("Student Login: http://127.0.0.1:5000/")
    print("Principal Dashboard:")
    print("http://127.0.0.1:5000/principal.html")
    print("--------------------------------")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )
