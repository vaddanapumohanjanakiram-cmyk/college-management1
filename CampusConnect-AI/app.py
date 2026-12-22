"""
CampusConnect AI - Main Flask Application
Smart College Management & Student Support System
"""

import os
import re
import secrets
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from chatbot import (
    SUGGESTED_QUESTIONS_EN,
    SUGGESTED_QUESTIONS_TE,
    process_chat_message,
)
from config import Config
from database import get_connection, init_db

app = Flask(__name__)
app.config.from_object(Config)

# Ensure database exists & is seeded on startup
init_db()

# Required documents mapping for certificate types
CERTIFICATE_DOCS = {
    "Bonafide Certificate": "College ID Card copy, Latest fee receipt",
    "Study Certificate": "College ID Card copy, Admission letter / Previous marks memo",
    "Conduct Certificate": "College ID Card copy, Fee clearance slip",
    "Internship NOC": "College ID Card copy, Internship offer email / letter",
    "Transfer Certificate (TC)": "No-Dues clearance form, Library return slip, College ID Card",
}

DEPARTMENTS = [
    "B.Tech Data Science",
    "B.Tech Computer Science",
    "B.Tech AI & ML",
    "B.Tech Electronics & Comm.",
    "B.Tech Information Technology",
]

DAYS_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


# ---------------------------------------------------------------------------
# Security Helpers & Context Processors
# ---------------------------------------------------------------------------

def get_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(24)
    return session["csrf_token"]


def get_chat_session_id() -> str:
    if "chat_session_id" not in session:
        session["chat_session_id"] = str(uuid.uuid4())
    return session["chat_session_id"]


def verify_csrf():
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    expected = session.get("csrf_token")
    if not expected or not token or not secrets.compare_digest(token, expected):
        return False
    return True


def current_student():
    if session.get("role") != "student" or not session.get("user_id"):
        return None
    conn = get_connection()
    row = conn.execute(
        "SELECT id, roll_number, full_name, email, phone, department, semester, section, hostel_resident, room_number, guardian_phone, created_at FROM students WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def current_admin():
    if session.get("role") != "admin" or not session.get("user_id"):
        return None
    conn = get_connection()
    row = conn.execute(
        "SELECT id, username, full_name, email, role, department, created_at FROM admins WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def student_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "student" or not session.get("user_id"):
            flash("Please log in as a student to access that page.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin" or not session.get("user_id"):
            flash("Administrator login required.", "danger")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


@app.before_request
def csrf_protect_mutations():
    """Validate CSRF tokens on state-changing requests (forms and JSON APIs)."""
    if request.method in ("POST", "PUT", "DELETE"):
        # Public stateless JSON chat allows same-origin session CSRF
        if not verify_csrf():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Invalid or missing security token. Please refresh the page."}), 403
            flash("Security check failed (expired session token). Please try again.", "danger")
            return redirect(request.referrer or url_for("index"))


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.context_processor
def inject_globals():
    return {
        "app_name": Config.APP_NAME,
        "app_tagline": Config.APP_TAGLINE,
        "college_name": Config.COLLEGE_NAME,
        "demo_notice": Config.DEMO_DATA_NOTICE,
        "csrf_token": get_csrf_token(),
        "user_role": session.get("role"),
        "user_name": session.get("user_name"),
        "user_initials": _initials(session.get("user_name") or "CC"),
        "suggested_en": SUGGESTED_QUESTIONS_EN,
        "suggested_te": SUGGESTED_QUESTIONS_TE,
        "current_year": datetime.now().year,
        "today_iso": datetime.now().strftime("%Y-%m-%d"),
    }


def _initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    if not parts:
        return "CC"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email or ""))


def _valid_date(date_str: str) -> bool:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


def _fmt_date(date_str: str) -> str:
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%d %b %Y")
    except (ValueError, TypeError):
        return date_str or ""


app.jinja_env.filters["fmt_date"] = _fmt_date


# ---------------------------------------------------------------------------
# Public Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    conn = get_connection()
    stats = {
        "students": conn.execute("SELECT COUNT(*) FROM students").fetchone()[0],
        "faqs": conn.execute("SELECT COUNT(*) FROM faqs WHERE is_active = 1").fetchone()[0],
        "chats": conn.execute("SELECT COUNT(*) FROM chat_history").fetchone()[0],
        "announcements": conn.execute("SELECT COUNT(*) FROM announcements").fetchone()[0],
    }
    latest_announcements = conn.execute(
        "SELECT id, title, content, category, priority, created_at FROM announcements ORDER BY pinned DESC, created_at DESC LIMIT 3"
    ).fetchall()
    upcoming_events = conn.execute(
        "SELECT title, event_type, start_date, end_date FROM academic_calendar WHERE start_date >= ? ORDER BY start_date ASC LIMIT 4",
        (datetime.now().strftime("%Y-%m-%d"),),
    ).fetchall()
    conn.close()
    return render_template(
        "index.html",
        stats=stats,
        latest_announcements=latest_announcements,
        upcoming_events=upcoming_events,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard"))
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    active_tab = request.args.get("tab", "student")
    if request.method == "POST":
        login_type = request.form.get("login_type", "student")
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        if not identifier or not password:
            flash("Please enter your credentials.", "warning")
            return render_template("login.html", active_tab=login_type)

        conn = get_connection()
        if login_type == "admin":
            admin = conn.execute(
                "SELECT * FROM admins WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
                (identifier, identifier),
            ).fetchone()
            conn.close()
            if admin and check_password_hash(admin["password_hash"], password):
                session.clear()
                session.permanent = True
                session["role"] = "admin"
                session["user_id"] = admin["id"]
                session["user_name"] = admin["full_name"]
                session["admin_role"] = admin["role"]
                session["csrf_token"] = secrets.token_hex(24)
                flash(f"Welcome back, {admin['full_name']}!", "success")
                return redirect(url_for("admin_dashboard"))
            flash("Invalid admin username/email or password.", "danger")
            return render_template("login.html", active_tab="admin")

        # Student login
        student = conn.execute(
            "SELECT * FROM students WHERE LOWER(roll_number) = LOWER(?) OR LOWER(email) = LOWER(?)",
            (identifier, identifier),
        ).fetchone()
        conn.close()
        if student and check_password_hash(student["password_hash"], password):
            session.clear()
            session.permanent = True
            session["role"] = "student"
            session["user_id"] = student["id"]
            session["user_name"] = student["full_name"]
            session["roll_number"] = student["roll_number"]
            session["csrf_token"] = secrets.token_hex(24)
            flash(f"Welcome back, {student['full_name']}!", "success")
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("student_dashboard"))

        flash("Invalid roll number/email or password.", "danger")
        return render_template("login.html", active_tab="student")

    return render_template("login.html", active_tab=active_tab)


@app.route("/admin/login")
def admin_login():
    return redirect(url_for("login", tab="admin"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard"))

    if request.method == "POST":
        roll = (request.form.get("roll_number") or "").strip().upper()
        name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        dept = (request.form.get("department") or "B.Tech Data Science").strip()
        section = (request.form.get("section") or "A").strip().upper()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        hostel = 1 if request.form.get("hostel_resident") == "1" else 0
        room = (request.form.get("room_number") or "").strip() or None
        try:
            semester = int(request.form.get("semester", 1))
        except ValueError:
            semester = 1

        errors = []
        if len(roll) < 4 or not re.match(r"^[A-Z0-9-]+$", roll):
            errors.append("Roll number must be at least 4 alphanumeric characters (e.g., 24DS109).")
        if len(name) < 2:
            errors.append("Please enter your full name.")
        if not _valid_email(email):
            errors.append("Please enter a valid email address.")
        if semester < 1 or semester > 8:
            errors.append("Semester must be between 1 and 8.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm:
            errors.append("Passwords do not match.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html", departments=DEPARTMENTS, form=request.form)

        conn = get_connection()
        exists = conn.execute(
            "SELECT id FROM students WHERE UPPER(roll_number) = ? OR LOWER(email) = ?",
            (roll, email),
        ).fetchone()
        if exists:
            conn.close()
            flash("An account with that Roll Number or Email already exists.", "warning")
            return render_template("register.html", departments=DEPARTMENTS, form=request.form)

        cur = conn.execute(
            """INSERT INTO students
               (roll_number, full_name, email, password_hash, phone, department, semester, section, hostel_resident, room_number)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (roll, name, email, generate_password_hash(password), phone, dept, semester, section, hostel, room),
        )
        new_id = cur.lastrowid

        # Seed a starter demo tuition fee record so the new student sees a complete dashboard
        due = (datetime.now() + timedelta(days=15)).strftime("%Y-%m-%d")
        conn.execute(
            """INSERT INTO fees (student_id, fee_type, semester, amount, paid_amount, due_date, status, notes)
               VALUES (?, 'Semester Tuition Fee', ?, 55000, 0, ?, 'Pending', 'Demo starter fee record created on registration.')""",
            (new_id, semester, due),
        )
        conn.commit()
        conn.close()

        flash("Registration successful! Please log in with your Roll Number and password.", "success")
        return redirect(url_for("login", tab="student"))

    return render_template("register.html", departments=DEPARTMENTS, form={})


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Student Dashboard & Feature Pages
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@student_required
def student_dashboard():
    student = current_student()
    conn = get_connection()
    today = datetime.now().strftime("%Y-%m-%d")
    day_name = datetime.now().strftime("%A")

    # Fee summary
    fees = conn.execute(
        "SELECT * FROM fees WHERE student_id = ? ORDER BY due_date ASC",
        (student["id"],),
    ).fetchall()
    total_fee = sum(r["amount"] for r in fees)
    total_paid = sum(r["paid_amount"] for r in fees)
    pending_balance = max(0, total_fee - total_paid)
    unpaid_fees = [r for r in fees if r["status"] != "Paid"]

    # Today's timetable
    today_classes = conn.execute(
        """SELECT * FROM timetables
           WHERE department = ? AND semester = ? AND section = ? AND day_of_week = ?
           ORDER BY period_number ASC""",
        (student["department"], student["semester"], student["section"], day_name),
    ).fetchall()

    # Certificates summary
    certs = conn.execute(
        "SELECT * FROM certificate_requests WHERE student_id = ? ORDER BY requested_at DESC",
        (student["id"],),
    ).fetchall()
    pending_certs = sum(1 for c in certs if c["status"] == "Pending")

    # Upcoming exams
    upcoming_exams = conn.execute(
        """SELECT * FROM examinations
           WHERE department = ? AND semester = ? AND exam_date >= ?
           ORDER BY exam_date ASC LIMIT 3""",
        (student["department"], student["semester"], today),
    ).fetchall()
    if not upcoming_exams:
        upcoming_exams = conn.execute(
            "SELECT * FROM examinations WHERE exam_date >= ? ORDER BY exam_date ASC LIMIT 3",
            (today,),
        ).fetchall()

    # Important reminders (fees due within 21 days + upcoming calendar deadlines/holidays/exams)
    reminders = []
    for f in unpaid_fees[:3]:
        reminders.append({
            "type": "Fee",
            "title": f"{f['fee_type']} — ₹{max(0, f['amount'] - f['paid_amount']):,.0f} due",
            "date": f["due_date"],
            "badge": "danger" if f["status"] == "Overdue" else "warning",
            "url": url_for("fees"),
        })
    cal_items = conn.execute(
        """SELECT title, event_type, start_date FROM academic_calendar
           WHERE start_date >= ? ORDER BY start_date ASC LIMIT 4""",
        (today,),
    ).fetchall()
    for c in cal_items:
        reminders.append({
            "type": c["event_type"],
            "title": c["title"],
            "date": c["start_date"],
            "badge": "purple" if c["event_type"] == "Exam" else ("info" if c["event_type"] == "Holiday" else "primary"),
            "url": url_for("calendar"),
        })
    reminders.sort(key=lambda x: x["date"])

    announcements = conn.execute(
        "SELECT * FROM announcements ORDER BY pinned DESC, created_at DESC LIMIT 4"
    ).fetchall()

    chat_count = conn.execute(
        "SELECT COUNT(*) FROM chat_history WHERE student_id = ?",
        (student["id"],),
    ).fetchone()[0]
    conn.close()

    return render_template(
        "student_dashboard.html",
        student=student,
        total_fee=total_fee,
        total_paid=total_paid,
        pending_balance=pending_balance,
        unpaid_count=len(unpaid_fees),
        today_name=day_name,
        today_classes=today_classes,
        certs=certs[:3],
        pending_certs=pending_certs,
        upcoming_exams=upcoming_exams,
        reminders=reminders[:6],
        announcements=announcements,
        chat_count=chat_count,
    )


@app.route("/chatbot")
def chatbot_page():
    student = current_student()
    conn = get_connection()
    if student:
        history = conn.execute(
            "SELECT * FROM chat_history WHERE student_id = ? ORDER BY id ASC LIMIT 50",
            (student["id"],),
        ).fetchall()
    else:
        history = conn.execute(
            "SELECT * FROM chat_history WHERE session_id = ? ORDER BY id ASC LIMIT 50",
            (get_chat_session_id(),),
        ).fetchall()
    faqs = conn.execute(
        "SELECT id, category, question_en, answer_en, question_te, answer_te, hit_count FROM faqs WHERE is_active = 1 ORDER BY hit_count DESC"
    ).fetchall()
    conn.close()
    return render_template("chatbot.html", student=student, history=history, faqs=faqs)


@app.route("/fees")
@student_required
def fees():
    student = current_student()
    conn = get_connection()
    fee_list = conn.execute(
        "SELECT * FROM fees WHERE student_id = ? ORDER BY CASE WHEN status='Overdue' THEN 0 WHEN status='Pending' THEN 1 WHEN status='Partial' THEN 2 ELSE 3 END, due_date ASC",
        (student["id"],),
    ).fetchall()
    conn.close()
    total_fee = sum(r["amount"] for r in fee_list)
    total_paid = sum(r["paid_amount"] for r in fee_list)
    return render_template(
        "fees.html",
        student=student,
        fees=fee_list,
        total_fee=total_fee,
        total_paid=total_paid,
        balance=max(0, total_fee - total_paid),
    )


@app.route("/fees/<int:fee_id>/demo-pay", methods=["POST"])
@student_required
def demo_pay_fee(fee_id: int):
    """Demo-only simulated payment so students can test the full fee lifecycle safely."""
    student = current_student()
    conn = get_connection()
    fee = conn.execute(
        "SELECT * FROM fees WHERE id = ? AND student_id = ?",
        (fee_id, student["id"]),
    ).fetchone()
    if not fee:
        conn.close()
        abort(404)
    if fee["status"] == "Paid":
        conn.close()
        flash("This fee is already paid.", "info")
        return redirect(url_for("fees"))

    receipt = f"DEMO-RCP-{datetime.now().strftime('%Y')}-{secrets.randbelow(9000) + 1000}"
    conn.execute(
        """UPDATE fees SET paid_amount = amount, status = 'Paid', receipt_no = ?,
           notes = 'Paid via hackathon demo payment simulation.', updated_at = CURRENT_TIMESTAMP
           WHERE id = ? AND student_id = ?""",
        (receipt, fee_id, student["id"]),
    )
    conn.commit()
    conn.close()
    flash(f"Demo payment recorded! Receipt No: {receipt} (No real money charged).", "success")
    return redirect(url_for("fees"))


@app.route("/timetable")
def timetable():
    student = current_student()
    selected_dept = request.args.get("department") or (student["department"] if student else "B.Tech Data Science")
    try:
        selected_sem = int(request.args.get("semester") or (student["semester"] if student else 1))
    except ValueError:
        selected_sem = 1
    selected_sec = (request.args.get("section") or (student["section"] if student else "A")).upper()

    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM timetables
           WHERE department = ? AND semester = ? AND section = ?
           ORDER BY period_number ASC""",
        (selected_dept, selected_sem, selected_sec),
    ).fetchall()
    depts = [r[0] for r in conn.execute("SELECT DISTINCT department FROM timetables ORDER BY department").fetchall()]
    conn.close()

    schedule = {day: [] for day in DAYS_ORDER}
    for r in rows:
        if r["day_of_week"] in schedule:
            schedule[r["day_of_week"]].append(r)

    return render_template(
        "timetable.html",
        student=student,
        schedule=schedule,
        days_order=DAYS_ORDER,
        today_name=datetime.now().strftime("%A"),
        departments=depts or DEPARTMENTS,
        selected_dept=selected_dept,
        selected_sem=selected_sem,
        selected_sec=selected_sec,
    )


@app.route("/exams")
def exams():
    student = current_student()
    selected_dept = request.args.get("department") or (student["department"] if student else "All")
    conn = get_connection()
    if selected_dept != "All":
        rows = conn.execute(
            "SELECT * FROM examinations WHERE department = ? ORDER BY exam_date ASC",
            (selected_dept,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM examinations ORDER BY exam_date ASC").fetchall()
    depts = [r[0] for r in conn.execute("SELECT DISTINCT department FROM examinations ORDER BY department").fetchall()]
    conn.close()
    return render_template(
        "exams.html",
        student=student,
        exams=rows,
        departments=depts,
        selected_dept=selected_dept,
    )


@app.route("/certificates", methods=["GET", "POST"])
@student_required
def certificates():
    student = current_student()
    conn = get_connection()
    if request.method == "POST":
        cert_type = (request.form.get("certificate_type") or "").strip()
        purpose = (request.form.get("purpose") or "").strip()
        if cert_type not in CERTIFICATE_DOCS:
            flash("Please select a valid certificate type.", "danger")
        elif len(purpose) < 5:
            flash("Please provide a brief purpose (at least 5 characters).", "warning")
        else:
            code = f"CERT-{datetime.now().year}-{secrets.randbelow(9000) + 1000}"
            conn.execute(
                """INSERT INTO certificate_requests
                   (tracking_code, student_id, certificate_type, purpose, required_docs, status)
                   VALUES (?, ?, ?, ?, ?, 'Pending')""",
                (code, student["id"], cert_type, purpose, CERTIFICATE_DOCS[cert_type]),
            )
            conn.commit()
            flash(f"Certificate request submitted! Tracking Code: {code}", "success")
            conn.close()
            return redirect(url_for("certificates"))

    requests_list = conn.execute(
        "SELECT * FROM certificate_requests WHERE student_id = ? ORDER BY requested_at DESC",
        (student["id"],),
    ).fetchall()
    conn.close()
    return render_template(
        "certificates.html",
        student=student,
        requests_list=requests_list,
        certificate_docs=CERTIFICATE_DOCS,
    )


@app.route("/hostel")
def hostel():
    conn = get_connection()
    category = request.args.get("category", "All")
    if category != "All":
        rules = conn.execute(
            "SELECT * FROM hostel_rules WHERE category = ? ORDER BY CASE severity WHEN 'Strict' THEN 0 WHEN 'Important' THEN 1 ELSE 2 END",
            (category,),
        ).fetchall()
    else:
        rules = conn.execute(
            "SELECT * FROM hostel_rules ORDER BY CASE severity WHEN 'Strict' THEN 0 WHEN 'Important' THEN 1 ELSE 2 END, category"
        ).fetchall()
    categories = [r[0] for r in conn.execute("SELECT DISTINCT category FROM hostel_rules ORDER BY category").fetchall()]
    warden = conn.execute("SELECT * FROM support_info WHERE department_name LIKE '%Hostel%' LIMIT 1").fetchone()
    conn.close()
    return render_template("hostel.html", rules=rules, categories=categories, selected_cat=category, warden=warden)


@app.route("/announcements")
def announcements():
    category = request.args.get("category", "All")
    conn = get_connection()
    if category != "All":
        rows = conn.execute(
            "SELECT * FROM announcements WHERE category = ? ORDER BY pinned DESC, created_at DESC",
            (category,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM announcements ORDER BY pinned DESC, created_at DESC"
        ).fetchall()
    categories = [r[0] for r in conn.execute("SELECT DISTINCT category FROM announcements ORDER BY category").fetchall()]
    conn.close()
    return render_template("announcements.html", announcements=rows, categories=categories, selected_cat=category)


@app.route("/calendar")
def calendar():
    event_type = request.args.get("type", "All")
    conn = get_connection()
    if event_type != "All":
        events = conn.execute(
            "SELECT * FROM academic_calendar WHERE event_type = ? ORDER BY start_date ASC",
            (event_type,),
        ).fetchall()
    else:
        events = conn.execute("SELECT * FROM academic_calendar ORDER BY start_date ASC").fetchall()
    conn.close()
    return render_template("calendar.html", events=events, selected_type=event_type)


@app.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    student = current_student()
    conn = get_connection()
    if request.method == "POST":
        action = request.form.get("action", "update_profile")
        if action == "update_profile":
            full_name = (request.form.get("full_name") or "").strip()
            phone = (request.form.get("phone") or "").strip()
            guardian_phone = (request.form.get("guardian_phone") or "").strip()
            hostel_resident = 1 if request.form.get("hostel_resident") == "1" else 0
            room_number = (request.form.get("room_number") or "").strip() or None
            if len(full_name) < 2:
                flash("Full name cannot be empty.", "danger")
            else:
                conn.execute(
                    """UPDATE students
                       SET full_name = ?, phone = ?, guardian_phone = ?, hostel_resident = ?, room_number = ?
                       WHERE id = ?""",
                    (full_name, phone, guardian_phone, hostel_resident, room_number, student["id"]),
                )
                conn.commit()
                session["user_name"] = full_name
                flash("Profile updated successfully!", "success")
        elif action == "change_password":
            curr_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            conf_pw = request.form.get("confirm_password") or ""
            row = conn.execute("SELECT password_hash FROM students WHERE id = ?", (student["id"],)).fetchone()
            if not row or not check_password_hash(row["password_hash"], curr_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "warning")
            elif new_pw != conf_pw:
                flash("New passwords do not match.", "danger")
            else:
                conn.execute(
                    "UPDATE students SET password_hash = ? WHERE id = ?",
                    (generate_password_hash(new_pw), student["id"]),
                )
                conn.commit()
                flash("Password changed securely!", "success")
        conn.close()
        return redirect(url_for("profile"))

    conn.close()
    return render_template("profile.html", student=student)


@app.route("/contact", methods=["GET", "POST"])
def contact():
    conn = get_connection()
    if request.method == "POST":
        student = current_student()
        name = (request.form.get("student_name") or (student["full_name"] if student else "")).strip()
        category = (request.form.get("category") or "Chatbot").strip()
        message = (request.form.get("message") or "").strip()
        try:
            rating = int(request.form.get("rating", 5))
        except ValueError:
            rating = 5
        rating = max(1, min(5, rating))

        if len(name) < 2 or len(message) < 5:
            flash("Please enter your name and a brief feedback message.", "warning")
        else:
            conn.execute(
                """INSERT INTO student_feedback (student_id, student_name, category, rating, message)
                   VALUES (?, ?, ?, ?, ?)""",
                (student["id"] if student else None, name, category, rating, message),
            )
            conn.commit()
            flash("Thank you for your feedback! Our team will review it shortly.", "success")
            conn.close()
            return redirect(url_for("contact"))

    support_list = conn.execute("SELECT * FROM support_info ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("contact.html", support_list=support_list, student=current_student())


# ---------------------------------------------------------------------------
# Admin Dashboard & CRUD Operations
# ---------------------------------------------------------------------------

@app.route("/admin")
@admin_required
def admin_dashboard():
    admin = current_admin()
    tab = request.args.get("tab", "overview")
    conn = get_connection()

    total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    total_chats = conn.execute("SELECT COUNT(*) FROM chat_history").fetchone()[0]
    answered_chats = conn.execute("SELECT COUNT(*) FROM chat_history WHERE is_answered = 1").fetchone()[0]
    unanswered_count = total_chats - answered_chats
    pending_certs = conn.execute("SELECT COUNT(*) FROM certificate_requests WHERE status = 'Pending'").fetchone()[0]
    pending_fees_count = conn.execute("SELECT COUNT(*) FROM fees WHERE status != 'Paid'").fetchone()[0]
    total_faqs = conn.execute("SELECT COUNT(*) FROM faqs WHERE is_active = 1").fetchone()[0]
    resolution_rate = round((answered_chats / total_chats) * 100, 1) if total_chats else 0.0

    # Estimated staff time saved (explicit assumption from config.py)
    minutes_saved = round(answered_chats * Config.MINUTES_SAVED_PER_ANSWERED_CHAT, 1)
    hours_saved = round(minutes_saved / 60.0, 2)
    staff_days_saved = round(hours_saved / Config.STAFF_HOURS_PER_DAY, 2)

    kpis = {
        "students": total_students,
        "chats": total_chats,
        "answered": answered_chats,
        "unanswered": unanswered_count,
        "resolution_rate": resolution_rate,
        "pending_certs": pending_certs,
        "pending_fees": pending_fees_count,
        "faqs": total_faqs,
        "hours_saved": hours_saved,
        "minutes_saved": minutes_saved,
        "staff_days_saved": staff_days_saved,
        "minutes_per_chat": Config.MINUTES_SAVED_PER_ANSWERED_CHAT,
    }

    students = conn.execute(
        "SELECT id, roll_number, full_name, email, phone, department, semester, section, hostel_resident, room_number, created_at FROM students ORDER BY created_at DESC"
    ).fetchall()
    faqs = conn.execute("SELECT * FROM faqs ORDER BY hit_count DESC, id DESC").fetchall()
    fees_list = conn.execute(
        """SELECT f.*, s.roll_number, s.full_name
           FROM fees f JOIN students s ON s.id = f.student_id
           ORDER BY f.due_date ASC"""
    ).fetchall()
    timetables = conn.execute(
        "SELECT * FROM timetables ORDER BY department, semester, section, CASE day_of_week WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2 WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4 WHEN 'Friday' THEN 5 WHEN 'Saturday' THEN 6 ELSE 7 END, period_number"
    ).fetchall()
    exams_list = conn.execute("SELECT * FROM examinations ORDER BY exam_date ASC").fetchall()
    announcements_list = conn.execute("SELECT * FROM announcements ORDER BY pinned DESC, created_at DESC").fetchall()
    hostel_list = conn.execute("SELECT * FROM hostel_rules ORDER BY category, id").fetchall()
    certs_list = conn.execute(
        """SELECT c.*, s.roll_number, s.full_name, s.department
           FROM certificate_requests c JOIN students s ON s.id = c.student_id
           ORDER BY CASE c.status WHEN 'Pending' THEN 0 WHEN 'Approved' THEN 1 WHEN 'Ready' THEN 2 ELSE 3 END, c.requested_at DESC"""
    ).fetchall()
    calendar_list = conn.execute("SELECT * FROM academic_calendar ORDER BY start_date ASC").fetchall()
    unanswered_list = conn.execute(
        """SELECT c.*, s.roll_number, s.full_name
           FROM chat_history c LEFT JOIN students s ON s.id = c.student_id
           WHERE c.is_answered = 0
           ORDER BY c.created_at DESC"""
    ).fetchall()
    top_faqs = conn.execute(
        "SELECT question_en, category, hit_count FROM faqs ORDER BY hit_count DESC LIMIT 6"
    ).fetchall()
    support_list = conn.execute("SELECT * FROM support_info ORDER BY id ASC").fetchall()
    feedback_list = conn.execute("SELECT * FROM student_feedback ORDER BY created_at DESC").fetchall()

    conn.close()
    return render_template(
        "admin_dashboard.html",
        admin=admin,
        active_tab=tab,
        kpis=kpis,
        students=students,
        faqs=faqs,
        fees_list=fees_list,
        timetables=timetables,
        exams_list=exams_list,
        announcements_list=announcements_list,
        hostel_list=hostel_list,
        certs_list=certs_list,
        calendar_list=calendar_list,
        unanswered_list=unanswered_list,
        top_faqs=top_faqs,
        support_list=support_list,
        feedback_list=feedback_list,
        departments=DEPARTMENTS,
        days_order=DAYS_ORDER,
    )


# --- Admin FAQ CRUD ---
@app.route("/admin/faqs/save", methods=["POST"])
@admin_required
def admin_save_faq():
    faq_id = request.form.get("id")
    cat = (request.form.get("category") or "General").strip()
    q_en = (request.form.get("question_en") or "").strip()
    a_en = (request.form.get("answer_en") or "").strip()
    q_te = (request.form.get("question_te") or "").strip() or None
    a_te = (request.form.get("answer_te") or "").strip() or None
    keywords = (request.form.get("keywords") or "").strip()
    dept = (request.form.get("department") or "Administration Office").strip()
    resolve_chat_id = request.form.get("resolve_chat_id")

    if not q_en or not a_en:
        flash("English question and answer are required.", "danger")
        return redirect(url_for("admin_dashboard", tab="faqs"))

    conn = get_connection()
    if faq_id:
        conn.execute(
            """UPDATE faqs SET category=?, question_en=?, answer_en=?, question_te=?, answer_te=?,
               keywords=?, department=?, updated_by=?, updated_at=CURRENT_TIMESTAMP WHERE id=?""",
            (cat, q_en, a_en, q_te, a_te, keywords, dept, session["user_id"], int(faq_id)),
        )
        flash("FAQ updated successfully.", "success")
    else:
        cur = conn.execute(
            """INSERT INTO faqs (category, question_en, answer_en, question_te, answer_te, keywords, department, updated_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (cat, q_en, a_en, q_te, a_te, keywords, dept, session["user_id"]),
        )
        if resolve_chat_id:
            conn.execute(
                "UPDATE chat_history SET is_answered = 1, matched_faq_id = ?, category = ? WHERE id = ?",
                (cur.lastrowid, cat, int(resolve_chat_id)),
            )
        flash("New FAQ added to the chatbot knowledge base!", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("admin_dashboard", tab="faqs"))


@app.route("/admin/faqs/<int:faq_id>/delete", methods=["POST"])
@admin_required
def admin_delete_faq(faq_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM faqs WHERE id = ?", (faq_id,))
    conn.commit()
    conn.close()
    flash("FAQ deleted.", "info")
    return redirect(url_for("admin_dashboard", tab="faqs"))


# --- Admin Certificate Review ---
@app.route("/admin/certificates/<int:cert_id>/update", methods=["POST"])
@admin_required
def admin_update_certificate(cert_id: int):
    status = request.form.get("status", "Pending")
    remarks = (request.form.get("admin_remarks") or "").strip()
    if status not in ("Pending", "Approved", "Ready", "Rejected"):
        flash("Invalid certificate status.", "danger")
        return redirect(url_for("admin_dashboard", tab="certificates"))
    conn = get_connection()
    conn.execute(
        """UPDATE certificate_requests
           SET status = ?, admin_remarks = ?, reviewed_by = ?, updated_at = CURRENT_TIMESTAMP
           WHERE id = ?""",
        (status, remarks, session["user_id"], cert_id),
    )
    conn.commit()
    conn.close()
    flash(f"Certificate request marked as {status}.", "success")
    return redirect(url_for("admin_dashboard", tab="certificates"))


# --- Admin Fee CRUD / Deadline Update ---
@app.route("/admin/fees/update", methods=["POST"])
@admin_required
def admin_update_fee():
    fee_id = request.form.get("id")
    due_date = (request.form.get("due_date") or "").strip()
    status = request.form.get("status", "Pending")
    paid_amount_raw = request.form.get("paid_amount", "0")
    notes = (request.form.get("notes") or "").strip()
    if not _valid_date(due_date) or status not in ("Paid", "Pending", "Partial", "Overdue"):
        flash("Invalid fee date or status.", "danger")
        return redirect(url_for("admin_dashboard", tab="fees"))
    try:
        paid_amount = float(paid_amount_raw)
    except ValueError:
        paid_amount = 0.0
    conn = get_connection()
    conn.execute(
        """UPDATE fees SET due_date = ?, status = ?, paid_amount = ?, notes = ?, updated_by = ?, updated_at = CURRENT_TIMESTAMP
           WHERE id = ?""",
        (due_date, status, paid_amount, notes, session["user_id"], int(fee_id)),
    )
    conn.commit()
    conn.close()
    flash("Fee record and deadline updated.", "success")
    return redirect(url_for("admin_dashboard", tab="fees"))


@app.route("/admin/fees/add", methods=["POST"])
@admin_required
def admin_add_fee():
    student_id = request.form.get("student_id")
    fee_type = (request.form.get("fee_type") or "").strip()
    due_date = (request.form.get("due_date") or "").strip()
    try:
        amount = float(request.form.get("amount", 0))
        semester = int(request.form.get("semester", 1))
    except ValueError:
        amount, semester = 0, 1
    if not student_id or not fee_type or amount <= 0 or not _valid_date(due_date):
        flash("Please provide valid student, fee type, amount, and due date.", "danger")
        return redirect(url_for("admin_dashboard", tab="fees"))
    conn = get_connection()
    conn.execute(
        """INSERT INTO fees (student_id, fee_type, semester, amount, paid_amount, due_date, status, updated_by)
           VALUES (?, ?, ?, ?, 0, ?, 'Pending', ?)""",
        (int(student_id), fee_type, semester, amount, due_date, session["user_id"]),
    )
    conn.commit()
    conn.close()
    flash("New fee record assigned.", "success")
    return redirect(url_for("admin_dashboard", tab="fees"))


# --- Admin Announcements CRUD ---
@app.route("/admin/announcements/save", methods=["POST"])
@admin_required
def admin_save_announcement():
    title = (request.form.get("title") or "").strip()
    content = (request.form.get("content") or "").strip()
    category = (request.form.get("category") or "General").strip()
    priority = request.form.get("priority", "Normal")
    pinned = 1 if request.form.get("pinned") == "1" else 0
    if not title or not content or priority not in ("High", "Normal", "Low"):
        flash("Announcement title and content are required.", "danger")
        return redirect(url_for("admin_dashboard", tab="announcements"))
    conn = get_connection()
    conn.execute(
        """INSERT INTO announcements (title, content, category, priority, pinned, created_by)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (title, content, category, priority, pinned, session["user_id"]),
    )
    conn.commit()
    conn.close()
    flash("Announcement published!", "success")
    return redirect(url_for("admin_dashboard", tab="announcements"))


@app.route("/admin/announcements/<int:ann_id>/delete", methods=["POST"])
@admin_required
def admin_delete_announcement(ann_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM announcements WHERE id = ?", (ann_id,))
    conn.commit()
    conn.close()
    flash("Announcement deleted.", "info")
    return redirect(url_for("admin_dashboard", tab="announcements"))


# --- Admin Timetables CRUD ---
@app.route("/admin/timetables/add", methods=["POST"])
@admin_required
def admin_add_timetable():
    dept = (request.form.get("department") or "").strip()
    sec = (request.form.get("section") or "A").strip().upper()
    day = (request.form.get("day_of_week") or "").strip()
    start_t = (request.form.get("start_time") or "").strip()
    end_t = (request.form.get("end_time") or "").strip()
    subject = (request.form.get("subject") or "").strip()
    faculty = (request.form.get("faculty") or "").strip()
    room = (request.form.get("room") or "").strip()
    try:
        sem = int(request.form.get("semester", 1))
        period = int(request.form.get("period_number", 1))
    except ValueError:
        sem, period = 1, 1
    if not dept or day not in DAYS_ORDER or not subject or not faculty:
        flash("Please fill in all required timetable fields.", "danger")
        return redirect(url_for("admin_dashboard", tab="timetables"))
    conn = get_connection()
    conn.execute(
        """INSERT INTO timetables (department, semester, section, day_of_week, period_number, start_time, end_time, subject, faculty, room)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (dept, sem, sec, day, period, start_t, end_t, subject, faculty, room),
    )
    conn.commit()
    conn.close()
    flash("Timetable period added.", "success")
    return redirect(url_for("admin_dashboard", tab="timetables"))


@app.route("/admin/timetables/<int:tt_id>/delete", methods=["POST"])
@admin_required
def admin_delete_timetable(tt_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM timetables WHERE id = ?", (tt_id,))
    conn.commit()
    conn.close()
    flash("Timetable entry removed.", "info")
    return redirect(url_for("admin_dashboard", tab="timetables"))


# --- Admin Examinations CRUD ---
@app.route("/admin/exams/add", methods=["POST"])
@admin_required
def admin_add_exam():
    dept = (request.form.get("department") or "").strip()
    exam_type = (request.form.get("exam_type") or "Semester End Exam").strip()
    code = (request.form.get("subject_code") or "").strip().upper()
    name = (request.form.get("subject_name") or "").strip()
    exam_date = (request.form.get("exam_date") or "").strip()
    start_t = (request.form.get("start_time") or "").strip()
    end_t = (request.form.get("end_time") or "").strip()
    room = (request.form.get("room") or "").strip()
    try:
        sem = int(request.form.get("semester", 1))
    except ValueError:
        sem = 1
    if not dept or not code or not name or not _valid_date(exam_date):
        flash("Please provide valid exam details and date.", "danger")
        return redirect(url_for("admin_dashboard", tab="exams"))
    conn = get_connection()
    conn.execute(
        """INSERT INTO examinations (department, semester, exam_type, subject_code, subject_name, exam_date, start_time, end_time, room)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (dept, sem, exam_type, code, name, exam_date, start_t, end_t, room),
    )
    conn.commit()
    conn.close()
    flash("Examination schedule entry added.", "success")
    return redirect(url_for("admin_dashboard", tab="exams"))


@app.route("/admin/exams/<int:exam_id>/delete", methods=["POST"])
@admin_required
def admin_delete_exam(exam_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM examinations WHERE id = ?", (exam_id,))
    conn.commit()
    conn.close()
    flash("Exam entry deleted.", "info")
    return redirect(url_for("admin_dashboard", tab="exams"))


# --- Admin Hostel Rules CRUD ---
@app.route("/admin/hostel/save", methods=["POST"])
@admin_required
def admin_save_hostel_rule():
    cat = (request.form.get("category") or "Discipline & Safety").strip()
    title = (request.form.get("rule_title") or "").strip()
    desc = (request.form.get("rule_description") or "").strip()
    severity = request.form.get("severity", "Standard")
    applies = (request.form.get("applies_to") or "All Hostels").strip()
    if not title or not desc or severity not in ("Standard", "Important", "Strict"):
        flash("Rule title and description are required.", "danger")
        return redirect(url_for("admin_dashboard", tab="hostel"))
    conn = get_connection()
    conn.execute(
        """INSERT INTO hostel_rules (category, rule_title, rule_description, severity, applies_to)
           VALUES (?, ?, ?, ?, ?)""",
        (cat, title, desc, severity, applies),
    )
    conn.commit()
    conn.close()
    flash("Hostel rule added.", "success")
    return redirect(url_for("admin_dashboard", tab="hostel"))


@app.route("/admin/hostel/<int:rule_id>/delete", methods=["POST"])
@admin_required
def admin_delete_hostel_rule(rule_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM hostel_rules WHERE id = ?", (rule_id,))
    conn.commit()
    conn.close()
    flash("Hostel rule removed.", "info")
    return redirect(url_for("admin_dashboard", tab="hostel"))


# --- Admin Calendar CRUD ---
@app.route("/admin/calendar/add", methods=["POST"])
@admin_required
def admin_add_calendar():
    title = (request.form.get("title") or "").strip()
    etype = request.form.get("event_type", "Event")
    start_d = (request.form.get("start_date") or "").strip()
    end_d = (request.form.get("end_date") or start_d).strip()
    desc = (request.form.get("description") or "").strip()
    if not title or not _valid_date(start_d) or etype not in ("Holiday", "Exam", "Event", "Deadline", "Academic"):
        flash("Please provide valid calendar event details.", "danger")
        return redirect(url_for("admin_dashboard", tab="calendar"))
    conn = get_connection()
    conn.execute(
        "INSERT INTO academic_calendar (title, event_type, start_date, end_date, description) VALUES (?, ?, ?, ?, ?)",
        (title, etype, start_d, end_d, desc),
    )
    conn.commit()
    conn.close()
    flash("Academic calendar event added.", "success")
    return redirect(url_for("admin_dashboard", tab="calendar"))


@app.route("/admin/calendar/<int:cal_id>/delete", methods=["POST"])
@admin_required
def admin_delete_calendar(cal_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM academic_calendar WHERE id = ?", (cal_id,))
    conn.commit()
    conn.close()
    flash("Calendar event removed.", "info")
    return redirect(url_for("admin_dashboard", tab="calendar"))


# --- Admin Support Info Update ---
@app.route("/admin/support/save", methods=["POST"])
@admin_required
def admin_save_support():
    sid = request.form.get("id")
    phone = (request.form.get("phone") or "").strip()
    email = (request.form.get("email") or "").strip()
    person = (request.form.get("contact_person") or "").strip()
    loc = (request.form.get("office_location") or "").strip()
    timings = (request.form.get("timings") or "").strip()
    if not sid or not phone or not _valid_email(email):
        flash("Please provide a valid email and phone number.", "danger")
        return redirect(url_for("admin_dashboard", tab="support"))
    conn = get_connection()
    conn.execute(
        """UPDATE support_info SET contact_person=?, email=?, phone=?, office_location=?, timings=? WHERE id=?""",
        (person, email, phone, loc, timings, int(sid)),
    )
    conn.commit()
    conn.close()
    flash("Support contact information updated.", "success")
    return redirect(url_for("admin_dashboard", tab="support"))


# --- Admin Feedback Status Update ---
@app.route("/admin/feedback/<int:fb_id>/status", methods=["POST"])
@admin_required
def admin_update_feedback(fb_id: int):
    status = request.form.get("status", "Reviewed")
    if status not in ("New", "Reviewed", "Resolved"):
        status = "Reviewed"
    conn = get_connection()
    conn.execute("UPDATE student_feedback SET status = ? WHERE id = ?", (status, fb_id))
    conn.commit()
    conn.close()
    flash(f"Feedback marked as {status}.", "success")
    return redirect(url_for("admin_dashboard", tab="feedback"))


# ---------------------------------------------------------------------------
# REST API Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/chat", methods=["POST"])
def api_chat():
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "")
    lang = payload.get("language", "auto")
    student = current_student()
    result = process_chat_message(
        message=message,
        session_id=get_chat_session_id(),
        student=student,
        preferred_lang=lang,
    )
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/chat/feedback", methods=["POST"])
def api_chat_feedback():
    payload = request.get_json(silent=True) or {}
    chat_id = payload.get("chat_id")
    helpful = 1 if payload.get("helpful") else 0
    if not chat_id:
        return jsonify({"error": "Missing chat_id"}), 400
    conn = get_connection()
    conn.execute("UPDATE chat_history SET helpful = ? WHERE id = ?", (helpful, int(chat_id)))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "helpful": helpful})


@app.route("/api/chat/history", methods=["GET"])
def api_chat_history():
    student = current_student()
    conn = get_connection()
    if student:
        rows = conn.execute(
            "SELECT id, user_message, bot_response, category, language, is_answered, created_at FROM chat_history WHERE student_id = ? ORDER BY id ASC LIMIT 50",
            (student["id"],),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, user_message, bot_response, category, language, is_answered, created_at FROM chat_history WHERE session_id = ? ORDER BY id ASC LIMIT 50",
            (get_chat_session_id(),),
        ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/chat/history", methods=["DELETE"])
def api_clear_chat_history():
    student = current_student()
    if student:
        conn = get_connection()
        conn.execute("DELETE FROM chat_history WHERE student_id = ?", (student["id"],))
        conn.commit()
        conn.close()
    session["chat_session_id"] = str(uuid.uuid4())
    return jsonify({"ok": True})


@app.route("/api/faqs/search", methods=["GET"])
def api_search_faqs():
    q = (request.args.get("q") or "").strip()
    lang = request.args.get("lang", "en")
    conn = get_connection()
    if not q:
        rows = conn.execute(
            "SELECT id, category, question_en, answer_en, question_te, answer_te, hit_count FROM faqs WHERE is_active = 1 ORDER BY hit_count DESC LIMIT 20"
        ).fetchall()
    else:
        like = f"%{q}%"
        rows = conn.execute(
            """SELECT id, category, question_en, answer_en, question_te, answer_te, hit_count
               FROM faqs
               WHERE is_active = 1
                 AND (question_en LIKE ? OR answer_en LIKE ? OR keywords LIKE ? OR category LIKE ?
                      OR COALESCE(question_te,'') LIKE ? OR COALESCE(answer_te,'') LIKE ?)
               ORDER BY hit_count DESC LIMIT 20""",
            (like, like, like, like, like, like),
        ).fetchall()
    conn.close()
    return jsonify([
        {
            "id": r["id"],
            "category": r["category"],
            "question": r["question_te"] if (lang == "te" and r["question_te"]) else r["question_en"],
            "answer": r["answer_te"] if (lang == "te" and r["answer_te"]) else r["answer_en"],
            "hit_count": r["hit_count"],
        }
        for r in rows
    ])


@app.route("/api/admin/analytics", methods=["GET"])
@admin_required
def api_admin_analytics():
    conn = get_connection()
    # Daily chat usage for the last 7 days
    labels = []
    chat_counts = []
    for days_ago in range(6, -1, -1):
        dt = datetime.now() - timedelta(days=days_ago)
        d_str = dt.strftime("%Y-%m-%d")
        labels.append(dt.strftime("%d %b"))
        cnt = conn.execute(
            "SELECT COUNT(*) FROM chat_history WHERE substr(created_at, 1, 10) = ?",
            (d_str,),
        ).fetchone()[0]
        chat_counts.append(cnt)

    # Popular question categories
    cat_rows = conn.execute(
        "SELECT category, COUNT(*) as cnt FROM chat_history GROUP BY category ORDER BY cnt DESC LIMIT 7"
    ).fetchall()

    # Certificate request statuses
    cert_rows = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM certificate_requests GROUP BY status"
    ).fetchall()

    # Student registrations by department
    dept_rows = conn.execute(
        "SELECT department, COUNT(*) as cnt FROM students GROUP BY department ORDER BY cnt DESC"
    ).fetchall()

    # Language breakdown
    lang_rows = conn.execute(
        "SELECT language, COUNT(*) as cnt FROM chat_history GROUP BY language"
    ).fetchall()

    conn.close()
    return jsonify({
        "daily_usage": {"labels": labels, "data": chat_counts},
        "categories": {"labels": [r["category"] for r in cat_rows], "data": [r["cnt"] for r in cat_rows]},
        "certificates": {"labels": [r["status"] for r in cert_rows], "data": [r["cnt"] for r in cert_rows]},
        "departments": {"labels": [r["department"].replace("B.Tech ", "") for r in dept_rows], "data": [r["cnt"] for r in dept_rows]},
        "languages": {"labels": [r["language"].upper() for r in lang_rows], "data": [r["cnt"] for r in lang_rows]},
    })


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, title="Access Denied", message="You do not have permission to view this page."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, title="Page Not Found", message="The page you requested could not be found."), 404


@app.errorhandler(500)
def server_error(_e):
    return render_template("error.html", code=500, title="Server Error", message="Something went wrong on our end. Please try again."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
