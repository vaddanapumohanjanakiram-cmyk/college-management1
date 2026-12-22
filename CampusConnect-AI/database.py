"""
CampusConnect AI - SQLite Database Layer
Creates normalized tables with foreign keys and seeds realistic DEMO data
for hackathon demonstration (idempotent initialization).
"""

import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from config import Config


def get_connection():
    """Return a SQLite connection with row factory and foreign keys enabled."""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Create all tables if they do not exist and seed initial demo data."""
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_number TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            phone TEXT,
            department TEXT NOT NULL DEFAULT 'B.Tech Data Science',
            semester INTEGER NOT NULL DEFAULT 1,
            section TEXT NOT NULL DEFAULT 'A',
            hostel_resident INTEGER NOT NULL DEFAULT 0,
            room_number TEXT,
            guardian_phone TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Administrator',
            department TEXT NOT NULL DEFAULT 'Administration',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS faqs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            question_en TEXT NOT NULL,
            answer_en TEXT NOT NULL,
            question_te TEXT,
            answer_te TEXT,
            keywords TEXT NOT NULL DEFAULT '',
            department TEXT NOT NULL DEFAULT 'Student Helpdesk',
            hit_count INTEGER NOT NULL DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            updated_by INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (updated_by) REFERENCES admins(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS fees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            fee_type TEXT NOT NULL,
            semester INTEGER NOT NULL,
            amount REAL NOT NULL,
            paid_amount REAL NOT NULL DEFAULT 0,
            due_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
                CHECK (status IN ('Paid', 'Pending', 'Partial', 'Overdue')),
            receipt_no TEXT,
            notes TEXT,
            updated_by INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (updated_by) REFERENCES admins(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS timetables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT NOT NULL,
            semester INTEGER NOT NULL,
            section TEXT NOT NULL DEFAULT 'A',
            day_of_week TEXT NOT NULL,
            period_number INTEGER NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            subject TEXT NOT NULL,
            faculty TEXT NOT NULL,
            room TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS examinations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT NOT NULL,
            semester INTEGER NOT NULL,
            exam_type TEXT NOT NULL,
            subject_code TEXT NOT NULL,
            subject_name TEXT NOT NULL,
            exam_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            room TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'General',
            priority TEXT NOT NULL DEFAULT 'Normal'
                CHECK (priority IN ('High', 'Normal', 'Low')),
            pinned INTEGER NOT NULL DEFAULT 0,
            expires_at TEXT,
            created_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES admins(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS hostel_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            rule_title TEXT NOT NULL,
            rule_description TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'Standard'
                CHECK (severity IN ('Standard', 'Important', 'Strict')),
            applies_to TEXT NOT NULL DEFAULT 'All Hostels',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS certificate_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_code TEXT UNIQUE NOT NULL,
            student_id INTEGER NOT NULL,
            certificate_type TEXT NOT NULL,
            purpose TEXT NOT NULL,
            required_docs TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
                CHECK (status IN ('Pending', 'Approved', 'Ready', 'Rejected')),
            admin_remarks TEXT,
            reviewed_by INTEGER,
            requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (reviewed_by) REFERENCES admins(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            session_id TEXT NOT NULL,
            user_message TEXT NOT NULL,
            bot_response TEXT NOT NULL,
            matched_faq_id INTEGER,
            category TEXT NOT NULL DEFAULT 'General',
            language TEXT NOT NULL DEFAULT 'en',
            confidence REAL NOT NULL DEFAULT 0.0,
            is_answered INTEGER NOT NULL DEFAULT 1,
            helpful INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE SET NULL,
            FOREIGN KEY (matched_faq_id) REFERENCES faqs(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS academic_calendar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            event_type TEXT NOT NULL
                CHECK (event_type IN ('Holiday', 'Exam', 'Event', 'Deadline', 'Academic')),
            start_date TEXT NOT NULL,
            end_date TEXT,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS support_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department_name TEXT UNIQUE NOT NULL,
            contact_person TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            office_location TEXT NOT NULL,
            timings TEXT NOT NULL,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS student_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            student_name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Chatbot',
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'New'
                CHECK (status IN ('New', 'Reviewed', 'Resolved')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE SET NULL
        );

        CREATE INDEX IF NOT EXISTS idx_fees_student ON fees(student_id);
        CREATE INDEX IF NOT EXISTS idx_cert_student ON certificate_requests(student_id);
        CREATE INDEX IF NOT EXISTS idx_chat_student ON chat_history(student_id);
        CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_history(session_id);
        CREATE INDEX IF NOT EXISTS idx_timetable_lookup ON timetables(department, semester, section, day_of_week);
        """
    )

    # Seed only if database is empty
    admin_count = cur.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if admin_count == 0:
        _seed_demo_data(cur)

    conn.commit()
    conn.close()


def _d(days_from_now: int) -> str:
    """Return YYYY-MM-DD relative to today so demo dates stay relevant."""
    return (datetime.now() + timedelta(days=days_from_now)).strftime("%Y-%m-%d")


def _ts(days_ago: int, hours_ago: int = 0) -> str:
    """Return timestamp string in the past for realistic analytics charts."""
    return (datetime.now() - timedelta(days=days_ago, hours=hours_ago)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _seed_demo_data(cur):
    # 1. Admins (Demo accounts)
    cur.executemany(
        """INSERT INTO admins (username, full_name, email, password_hash, role, department, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                "admin",
                "Dr. Ramesh Naidu (Demo Admin)",
                "admin@campusconnect.edu",
                generate_password_hash("Admin@123"),
                "Chief Administrator",
                "Administration",
                _ts(60),
            ),
            (
                "examcell",
                "Prof. Kavitha Rao (Demo)",
                "exams@campusconnect.edu",
                generate_password_hash("Exam@123"),
                "Exam Controller",
                "Examination Cell",
                _ts(45),
            ),
        ],
    )
    admin_id = cur.execute("SELECT id FROM admins WHERE username='admin'").fetchone()[0]

    # 2. Students (Demo accounts)
    student_pw = generate_password_hash("Student@123")
    demo_students = [
        ("24DS101", "Aarav Sharma", "aarav.ds@campusconnect.edu", student_pw, "9876501101",
         "B.Tech Data Science", 1, "A", 1, "BH-204", "9876500001", _ts(55)),
        ("24DS102", "Ananya Reddy", "ananya.ds@campusconnect.edu", student_pw, "9876501102",
         "B.Tech Data Science", 1, "A", 1, "GH-112", "9876500002", _ts(48)),
        ("24DS103", "Karthik Varma", "karthik.ds@campusconnect.edu", student_pw, "9876501103",
         "B.Tech Data Science", 1, "A", 0, None, "9876500003", _ts(36)),
        ("24DS104", "Sneha Kulkarni", "sneha.ds@campusconnect.edu", student_pw, "9876501104",
         "B.Tech Data Science", 1, "A", 1, "GH-208", "9876500004", _ts(28)),
        ("24DS105", "Rohan Teja", "rohan.ds@campusconnect.edu", student_pw, "9876501105",
         "B.Tech Data Science", 1, "B", 1, "BH-309", "9876500005", _ts(19)),
        ("24CS201", "Meghana Nair", "meghana.cs@campusconnect.edu", student_pw, "9876501106",
         "B.Tech Computer Science", 2, "A", 0, None, "9876500006", _ts(12)),
        ("24CS202", "Vikram Chowdary", "vikram.cs@campusconnect.edu", student_pw, "9876501107",
         "B.Tech Computer Science", 2, "A", 1, "BH-115", "9876500007", _ts(5)),
        ("24DS106", "Pooja Sai", "pooja.ds@campusconnect.edu", student_pw, "9876501108",
         "B.Tech Data Science", 1, "A", 0, None, "9876500008", _ts(2)),
    ]
    cur.executemany(
        """INSERT INTO students
           (roll_number, full_name, email, password_hash, phone, department, semester, section,
            hostel_resident, room_number, guardian_phone, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        demo_students,
    )
    student_rows = {
        r["roll_number"]: r["id"]
        for r in cur.execute("SELECT id, roll_number FROM students").fetchall()
    }

    # 3. Support Info Directory
    support_rows = [
        ("Administration Office", "Mr. Srinivas Murthy", "admin.office@campusconnect.edu",
         "+91 40-2345-6100", "Block A, Ground Floor, Room 102", "Mon–Sat, 9:30 AM – 4:30 PM",
         "General inquiries, ID cards, admissions, student records, and official notices."),
        ("Accounts & Fee Section", "Ms. Lakshmi Devi", "fees@campusconnect.edu",
         "+91 40-2345-6105", "Block A, Ground Floor, Counter 3", "Mon–Fri, 10:00 AM – 3:30 PM",
         "Tuition fees, hostel fees, payment receipts, scholarships, and late fee waivers."),
        ("Examination Cell", "Prof. Kavitha Rao", "exams@campusconnect.edu",
         "+91 40-2345-6120", "Block B, 1st Floor, Room 204", "Mon–Sat, 9:30 AM – 4:30 PM",
         "Semester timetables, hall tickets, mid-term results, revaluation, and transcripts."),
        ("Academic & Certificates Desk", "Mr. Prasad Kumar", "certificates@campusconnect.edu",
         "+91 40-2345-6112", "Block A, 1st Floor, Room 115", "Mon–Fri, 10:00 AM – 4:00 PM",
         "Bonafide, Study, Conduct, Transfer (TC), and Internship NOC certificates."),
        ("Hostel Warden Office", "Dr. Rajeshwari & Mr. Mahesh", "hostel@campusconnect.edu",
         "+91 40-2345-6140", "Central Hostel Block, Ground Floor", "Daily, 7:00 AM – 9:00 PM (24/7 Emergency)",
         "Room allotment, gate passes, mess feedback, discipline rules, and medical aid."),
        ("Central Library", "Ms. Padmavathi G.", "library@campusconnect.edu",
         "+91 40-2345-6155", "Knowledge Center, 2nd Floor", "Mon–Sat, 8:00 AM – 8:00 PM; Sun 9:00 AM – 1:00 PM",
         "Book borrowing, digital journals, e-resources, exam question banks, and reading hall."),
        ("IT & Portal Helpdesk", "Mr. Nikhil Rao", "ithelp@campusconnect.edu",
         "+91 40-2345-6180", "Block C, Lab 301", "Mon–Sat, 9:00 AM – 5:00 PM",
         "Campus Wi-Fi, portal login issues, password resets, and LMS access."),
    ]
    cur.executemany(
        """INSERT INTO support_info
           (department_name, contact_person, email, phone, office_location, timings, description)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        support_rows,
    )

    # 4. Fees (personalized per student)
    fee_rows = [
        (student_rows["24DS101"], "Semester Tuition Fee", 1, 55000, 35000, _d(9), "Partial", "RCP-2026-1012", "Installment 1 paid; balance due before deadline.", admin_id),
        (student_rows["24DS101"], "Hostel & Mess Fee", 1, 28000, 28000, _d(-12), "Paid", "RCP-2026-0844", "Cleared via online transfer (Demo).", admin_id),
        (student_rows["24DS101"], "Examination Fee", 1, 1800, 0, _d(14), "Pending", None, "Mandatory for Semester 1 End Exams.", admin_id),
        (student_rows["24DS101"], "Library & Lab Caution Deposit", 1, 3000, 3000, _d(-30), "Paid", "RCP-2026-0501", "Refundable upon course completion.", admin_id),
        (student_rows["24DS102"], "Semester Tuition Fee", 1, 55000, 55000, _d(9), "Paid", "RCP-2026-1003", "Full payment received.", admin_id),
        (student_rows["24DS102"], "Hostel & Mess Fee", 1, 28000, 14000, _d(5), "Partial", "RCP-2026-0912", "Second half pending.", admin_id),
        (student_rows["24DS102"], "Examination Fee", 1, 1800, 0, _d(14), "Pending", None, "Regular Semester 1 exam fee.", admin_id),
        (student_rows["24DS103"], "Semester Tuition Fee", 1, 55000, 0, _d(9), "Pending", None, "Scholarship adjustment under review.", admin_id),
        (student_rows["24DS103"], "Bus Transport Fee", 1, 12000, 12000, _d(-20), "Paid", "RCP-2026-0611", "Route 4 - Kukatpally.", admin_id),
        (student_rows["24DS104"], "Semester Tuition Fee", 1, 55000, 55000, _d(9), "Paid", "RCP-2026-1020", "Cleared.", admin_id),
        (student_rows["24DS104"], "Examination Fee", 1, 1800, 0, _d(-2), "Overdue", None, "Late fee of ₹100 may apply.", admin_id),
        (student_rows["24DS105"], "Semester Tuition Fee", 1, 55000, 27500, _d(9), "Partial", "RCP-2026-0991", "Balance due soon.", admin_id),
        (student_rows["24CS201"], "Semester Tuition Fee", 2, 58000, 58000, _d(9), "Paid", "RCP-2026-1009", "Cleared.", admin_id),
        (student_rows["24CS202"], "Semester Tuition Fee", 2, 58000, 0, _d(9), "Pending", None, "Pay before deadline to avoid late charges.", admin_id),
    ]
    cur.executemany(
        """INSERT INTO fees
           (student_id, fee_type, semester, amount, paid_amount, due_date, status, receipt_no, notes, updated_by)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        fee_rows,
    )

    # 5. Timetables (B.Tech Data Science Sem 1 Sec A, plus B sample & CS sample)
    tt_rows = [
        # Monday
        ("B.Tech Data Science", 1, "A", "Monday", 1, "09:15 AM", "10:05 AM", "Mathematics for Data Science", "Dr. S. Rao", "C-201"),
        ("B.Tech Data Science", 1, "A", "Monday", 2, "10:05 AM", "10:55 AM", "Python Programming", "Ms. Priya Menon", "C-201"),
        ("B.Tech Data Science", 1, "A", "Monday", 3, "11:10 AM", "12:00 PM", "Applied Physics", "Dr. K. Murthy", "C-201"),
        ("B.Tech Data Science", 1, "A", "Monday", 4, "12:00 PM", "12:50 PM", "Technical English", "Ms. Anjali Das", "C-201"),
        ("B.Tech Data Science", 1, "A", "Monday", 5, "01:45 PM", "03:25 PM", "Python Programming Lab", "Ms. Priya Menon", "DS Lab 1"),
        # Tuesday
        ("B.Tech Data Science", 1, "A", "Tuesday", 1, "09:15 AM", "10:05 AM", "Python Programming", "Ms. Priya Menon", "C-201"),
        ("B.Tech Data Science", 1, "A", "Tuesday", 2, "10:05 AM", "10:55 AM", "Foundations of Data Science", "Dr. Arjun Verma", "C-201"),
        ("B.Tech Data Science", 1, "A", "Tuesday", 3, "11:10 AM", "12:00 PM", "Mathematics for Data Science", "Dr. S. Rao", "C-201"),
        ("B.Tech Data Science", 1, "A", "Tuesday", 4, "12:00 PM", "12:50 PM", "Engineering Graphics", "Mr. Ravi Kiran", "Hall D2"),
        ("B.Tech Data Science", 1, "A", "Tuesday", 5, "01:45 PM", "03:25 PM", "Data Literacy & Excel Lab", "Dr. Arjun Verma", "DS Lab 2"),
        # Wednesday
        ("B.Tech Data Science", 1, "A", "Wednesday", 1, "09:15 AM", "10:05 AM", "Applied Physics", "Dr. K. Murthy", "C-201"),
        ("B.Tech Data Science", 1, "A", "Wednesday", 2, "10:05 AM", "10:55 AM", "Mathematics for Data Science", "Dr. S. Rao", "C-201"),
        ("B.Tech Data Science", 1, "A", "Wednesday", 3, "11:10 AM", "12:00 PM", "Foundations of Data Science", "Dr. Arjun Verma", "C-201"),
        ("B.Tech Data Science", 1, "A", "Wednesday", 4, "12:00 PM", "12:50 PM", "Python Programming", "Ms. Priya Menon", "C-201"),
        ("B.Tech Data Science", 1, "A", "Wednesday", 5, "01:45 PM", "03:25 PM", "Applied Physics Lab", "Dr. K. Murthy", "Physics Lab"),
        # Thursday
        ("B.Tech Data Science", 1, "A", "Thursday", 1, "09:15 AM", "10:05 AM", "Foundations of Data Science", "Dr. Arjun Verma", "C-201"),
        ("B.Tech Data Science", 1, "A", "Thursday", 2, "10:05 AM", "10:55 AM", "Technical English", "Ms. Anjali Das", "C-201"),
        ("B.Tech Data Science", 1, "A", "Thursday", 3, "11:10 AM", "12:00 PM", "Python Programming", "Ms. Priya Menon", "C-201"),
        ("B.Tech Data Science", 1, "A", "Thursday", 4, "12:00 PM", "12:50 PM", "Mathematics for Data Science", "Dr. S. Rao", "C-201"),
        ("B.Tech Data Science", 1, "A", "Thursday", 5, "01:45 PM", "03:25 PM", "Communication Skills Lab", "Ms. Anjali Das", "Lang Lab"),
        # Friday
        ("B.Tech Data Science", 1, "A", "Friday", 1, "09:15 AM", "10:05 AM", "Mathematics for Data Science", "Dr. S. Rao", "C-201"),
        ("B.Tech Data Science", 1, "A", "Friday", 2, "10:05 AM", "10:55 AM", "Applied Physics", "Dr. K. Murthy", "C-201"),
        ("B.Tech Data Science", 1, "A", "Friday", 3, "11:10 AM", "12:00 PM", "Engineering Graphics", "Mr. Ravi Kiran", "Hall D2"),
        ("B.Tech Data Science", 1, "A", "Friday", 4, "12:00 PM", "12:50 PM", "Foundations of Data Science", "Dr. Arjun Verma", "C-201"),
        ("B.Tech Data Science", 1, "A", "Friday", 5, "01:45 PM", "03:25 PM", "Hackathon & Coding Club", "Dr. Arjun Verma", "Innovation Hub"),
        # Saturday (Half day)
        ("B.Tech Data Science", 1, "A", "Saturday", 1, "09:15 AM", "10:05 AM", "Mentoring & Doubts Session", "Ms. Priya Menon", "C-201"),
        ("B.Tech Data Science", 1, "A", "Saturday", 2, "10:05 AM", "11:45 AM", "Aptitude & Data Science Seminar", "Guest Faculty", "Auditorium"),
        # Section B sample
        ("B.Tech Data Science", 1, "B", "Monday", 1, "09:15 AM", "10:05 AM", "Python Programming", "Mr. Suresh P.", "C-202"),
        ("B.Tech Data Science", 1, "B", "Monday", 2, "10:05 AM", "10:55 AM", "Mathematics for Data Science", "Dr. S. Rao", "C-202"),
        # CS Sem 2 sample
        ("B.Tech Computer Science", 2, "A", "Monday", 1, "09:15 AM", "10:05 AM", "Data Structures", "Prof. Kiran M.", "B-104"),
        ("B.Tech Computer Science", 2, "A", "Monday", 2, "10:05 AM", "10:55 AM", "Discrete Mathematics", "Dr. Meera L.", "B-104"),
    ]
    cur.executemany(
        """INSERT INTO timetables
           (department, semester, section, day_of_week, period_number, start_time, end_time, subject, faculty, room)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        tt_rows,
    )

    # 6. Examinations
    exam_rows = [
        ("B.Tech Data Science", 1, "Semester End Exam", "DS101", "Mathematics for Data Science", _d(18), "10:00 AM", "01:00 PM", "Block B Hall 1"),
        ("B.Tech Data Science", 1, "Semester End Exam", "DS102", "Python Programming", _d(20), "10:00 AM", "01:00 PM", "Block B Hall 1"),
        ("B.Tech Data Science", 1, "Semester End Exam", "DS103", "Foundations of Data Science", _d(22), "10:00 AM", "01:00 PM", "Block B Hall 2"),
        ("B.Tech Data Science", 1, "Semester End Exam", "DS104", "Applied Physics", _d(25), "10:00 AM", "01:00 PM", "Block B Hall 2"),
        ("B.Tech Data Science", 1, "Semester End Exam", "DS105", "Technical English", _d(27), "10:00 AM", "01:00 PM", "Block B Hall 1"),
        ("B.Tech Data Science", 1, "Practical Lab Exam", "DS106L", "Python Programming Lab", _d(15), "09:30 AM", "12:30 PM", "DS Lab 1"),
        ("B.Tech Computer Science", 2, "Semester End Exam", "CS201", "Data Structures", _d(19), "02:00 PM", "05:00 PM", "Block C Hall 3"),
        ("B.Tech Computer Science", 2, "Semester End Exam", "CS202", "Discrete Mathematics", _d(21), "02:00 PM", "05:00 PM", "Block C Hall 3"),
    ]
    cur.executemany(
        """INSERT INTO examinations
           (department, semester, exam_type, subject_code, subject_name, exam_date, start_time, end_time, room)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        exam_rows,
    )

    # 7. Announcements
    ann_rows = [
        ("Semester Fee Payment Deadline Reminder",
         "All students with pending tuition or examination fees are requested to clear dues before the upcoming deadline to avoid late fee charges. Demo receipts are generated automatically on payment verification.",
         "Fees", "High", 1, _d(10), admin_id, _ts(1)),
        ("Semester 1 End Examination Schedule Published",
         "The tentative Semester End Examination timetable for B.Tech Data Science (Sem 1) and Computer Science (Sem 2) is now live. Hall tickets will be released 5 days before the first exam.",
         "Exams", "High", 1, _d(28), admin_id, _ts(2)),
        ("Campus Hackathon 2026: Build for Campus",
         "Registrations are open for the 24-hour Campus Innovation Hackathon at the Innovation Hub. Teams of 2–4 students from all branches can participate. Certificates and prizes await!",
         "Events", "Normal", 0, _d(14), admin_id, _ts(4)),
        ("Extended Library Hours During Exam Season",
         "The Central Library reading hall will remain open until 9:30 PM from next week onwards to support students preparing for semester examinations.",
         "Library", "Normal", 0, _d(30), admin_id, _ts(5)),
        ("Digital Certificate Request Portal Live",
         "Students can now apply online for Bonafide, Study, Conduct, and Internship NOC certificates directly from CampusConnect AI and track approval status in real time.",
         "Academic", "Normal", 0, _d(60), admin_id, _ts(7)),
    ]
    cur.executemany(
        """INSERT INTO announcements
           (title, content, category, priority, pinned, expires_at, created_by, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        ann_rows,
    )

    # 8. Hostel Rules
    hostel_rows = [
        ("Curfew & Attendance", "Night Curfew Timing",
         "All hostel residents must return to their respective blocks by 9:00 PM (Mon–Sat) and 8:30 PM on Sundays. Biometric roll call is taken daily at 9:15 PM.",
         "Strict", "All Hostels"),
        ("Leave & Gate Pass", "Prior Outing Permission",
         "For overnight stays or home visits, submit a gate pass request at the Warden Office at least 24 hours in advance with parent/guardian SMS confirmation.",
         "Important", "All Hostels"),
        ("Mess & Dining", "Dining Hall Timings",
         "Breakfast: 7:30–8:45 AM | Lunch: 12:30–2:00 PM | Snacks: 4:45–5:30 PM | Dinner: 7:30–9:00 PM. Wasting food is discouraged; inform mess supervisor if absent.",
         "Standard", "All Hostels"),
        ("Visitors", "Visitor Entry Restrictions",
         "Visitors are permitted only in the common lobby between 4:00 PM and 6:30 PM after signing the security register. Outside guests are not allowed inside resident rooms.",
         "Strict", "All Hostels"),
        ("Discipline & Safety", "Quiet Hours & Study Environment",
         "Silence must be maintained from 10:00 PM to 6:00 AM. Loud music, ragging, smoking, alcohol, or prohibited substances lead to strict disciplinary action.",
         "Strict", "All Hostels"),
        ("Appliances & Utilities", "Electrical Appliances Policy",
         "High-wattage appliances such as heaters, immersion rods, and electric stoves are strictly prohibited inside rooms to prevent fire hazards.",
         "Important", "All Hostels"),
        ("Cleanliness", "Room Inspection & Maintenance",
         "Weekly room cleanliness checks occur every Sunday morning. Report plumbing or electrical faults immediately at the hostel maintenance desk.",
         "Standard", "All Hostels"),
    ]
    cur.executemany(
        """INSERT INTO hostel_rules
           (category, rule_title, rule_description, severity, applies_to)
           VALUES (?, ?, ?, ?, ?)""",
        hostel_rows,
    )

    # 9. Certificate Requests
    cert_rows = [
        ("CERT-2026-1001", student_rows["24DS101"], "Bonafide Certificate",
         "Education loan renewal at nationalized bank",
         "College ID Card copy, Latest fee receipt",
         "Ready", "Signed by Principal. Collect from Room 115 with ID card.", admin_id, _ts(6), _ts(1)),
        ("CERT-2026-1002", student_rows["24DS101"], "Internship NOC",
         "Summer Data Science Virtual Internship application",
         "College ID Card copy, Offer letter / internship email",
         "Pending", "Under review by Department Coordinator.", None, _ts(1), _ts(1)),
        ("CERT-2026-1003", student_rows["24DS102"], "Study Certificate",
         "State scholarship portal verification",
         "College ID Card copy, Previous semester marks memo / admission letter",
         "Approved", "Approved; printing in progress.", admin_id, _ts(4), _ts(2)),
        ("CERT-2026-1004", student_rows["24DS103"], "Conduct Certificate",
         "Passport application verification",
         "College ID Card copy, Fee clearance slip",
         "Pending", None, None, _ts(2), _ts(2)),
        ("CERT-2026-1005", student_rows["24DS104"], "Bonafide Certificate",
         "Bus pass renewal",
         "College ID Card copy, Latest fee receipt",
         "Rejected", "Please upload/attach cleared fee receipt and reapply.", admin_id, _ts(5), _ts(3)),
    ]
    cur.executemany(
        """INSERT INTO certificate_requests
           (tracking_code, student_id, certificate_type, purpose, required_docs, status,
            admin_remarks, reviewed_by, requested_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        cert_rows,
    )

    # 10. Academic Calendar
    cal_rows = [
        ("Tuition Fee Payment Deadline", "Deadline", _d(9), _d(9), "Last date to pay Semester Tuition Fee without late charges."),
        ("Pongal / Sankranti Festival Holiday", "Holiday", _d(12), _d(14), "College and offices remain closed for Sankranti celebrations."),
        ("Practical Lab Examinations", "Exam", _d(15), _d(16), "Internal & external lab assessments for Sem 1 Data Science."),
        ("Semester 1 End Examinations", "Exam", _d(18), _d(27), "Written theory examinations as per Examination Cell timetable."),
        ("Republic Day Celebration", "Holiday", _d(35), _d(35), "Flag hoisting at 8:30 AM; regular classes remain suspended."),
        ("Annual Data Science Symposium", "Event", _d(42), _d(43), "Technical paper presentations, AI workshops, and poster expo."),
        ("Semester 2 Classes Commence", "Academic", _d(49), _d(49), "Orientation and commencement of next academic semester."),
        ("Exam Fee Payment Cutoff", "Deadline", _d(14), _d(14), "Final date to clear regular examination fee without penalty."),
        ("Maha Shivaratri Holiday", "Holiday", _d(56), _d(56), "Public holiday — college closed."),
    ]
    cur.executemany(
        """INSERT INTO academic_calendar
           (title, event_type, start_date, end_date, description)
           VALUES (?, ?, ?, ?, ?)""",
        cal_rows,
    )

    # 11. FAQs (English + Telugu bilingual support)
    faq_rows = [
        ("Certificates",
         "How can I apply for a bonafide certificate?",
         "You can apply online from the **Certificates** page in CampusConnect AI. Select *Bonafide Certificate*, enter the purpose (e.g., scholarship, bank loan, bus pass), and submit. Processing usually takes 2–3 working days. You will receive a tracking code like `CERT-2026-XXXX`.",
         "బోనఫైడ్ సర్టిఫికెట్ కోసం నేను ఎలా దరఖాస్తు చేసుకోవాలి?",
         "CampusConnect AI లోని **Certificates** పేజీ నుండి మీరు ఆన్‌లైన్‌లో దరఖాస్తు చేసుకోవచ్చు. *Bonafide Certificate* ఎంచుకుని, కారణాన్ని నమోదు చేసి సబ్మిట్ చేయండి. సాధారణంగా 2–3 పని దినాలలో ప్రాసెస్ అవుతుంది. మీకు `CERT-2026-XXXX` ట్రాకింగ్ కోడ్ లభిస్తుంది.",
         "bonafide,certificate,apply,study certificate,how to get bonafide,బోనఫైడ్,సర్టిఫికెట్,దరఖాస్తు",
         "Academic & Certificates Desk", 28, 1, admin_id),
        ("Certificates",
         "What documents are required for certificates?",
         "Required documents by certificate type:\n• **Bonafide Certificate**: College ID Card copy & latest fee receipt.\n• **Study Certificate**: College ID Card copy & admission letter / previous marks memo.\n• **Conduct Certificate**: College ID Card copy & fee clearance slip.\n• **Internship NOC**: College ID Card copy & internship offer email/letter.\n• **Transfer Certificate (TC)**: No-Dues clearance form, Library return slip & ID Card.",
         "సర్టిఫికెట్లకు ఏ పత్రాలు అవసరం?",
         "సర్టిఫికెట్ రకాన్ని బట్టి అవసరమైన పత్రాలు:\n• **బోనఫైడ్ సర్టిఫికెట్**: కాలేజీ ID కార్డ్ కాపీ & తాజా ఫీజు రసీదు.\n• **స్టడీ సర్టిఫికెట్**: కాలేజీ ID కార్డ్ కాపీ & అడ్మిషన్ లెటర్ / మార్కుల మెమో.\n• **కాండక్ట్ సర్టిఫికెట్**: కాలేజీ ID కార్డ్ & ఫీజు క్లియరెన్స్ స్లిప్.\n• **ఇంటర్న్‌షిప్ NOC**: కాలేజీ ID కార్డ్ & ఆఫర్ లెటర్/ఈమెయిల్.\n• **TC**: నో-డ్యూస్ ఫారం, లైబ్రరీ స్లిప్ & ID కార్డ్.",
         "documents,required,certificate docs,proof,what documents,bonafide documents,tc,noc,పత్రాలు,డాక్యుమెంట్లు",
         "Academic & Certificates Desk", 21, 1, admin_id),
        ("Library",
         "What is the library timing?",
         "The **Central Library** (Knowledge Center, 2nd Floor) is open:\n• **Monday – Saturday**: 8:00 AM to 8:00 PM\n• **Sunday**: 9:00 AM to 1:00 PM\n• **During Exams**: Extended reading hall hours until 9:30 PM.\nStudents can borrow up to 4 books for 14 days using their college ID card.",
         "లైబ్రరీ సమయాలు ఏమిటి?",
         "**సెంట్రల్ లైబ్రరీ** (నాలెడ్జ్ సెంటర్, 2వ అంతస్తు) సమయాలు:\n• **సోమవారం – శనివారం**: ఉదయం 8:00 నుండి రాత్రి 8:00 వరకు\n• **ఆదివారం**: ఉదయం 9:00 నుండి మధ్యాహ్నం 1:00 వరకు\n• **పరీక్షల సమయంలో**: రాత్రి 9:30 వరకు పొడిగించబడిన వేళలు.\nకాలేజీ ID కార్డ్‌తో 14 రోజులకు 4 పుస్తకాలు తీసుకోవచ్చు.",
         "library,timing,hours,books,reading hall,borrow,open,close,లైబ్రరీ,సమయం,పుస్తకాలు",
         "Central Library", 19, 1, admin_id),
        ("Fees",
         "How can I pay my college fees and get a receipt?",
         "Fees can be paid at the **Accounts & Fee Section** (Block A, Ground Floor, Counter 3, Mon–Fri 10:00 AM–3:30 PM) via UPI/Card/Demand Draft or through the official bank portal. Bring your Roll Number. After verification, your receipt number appears in the **Fees** page.",
         "నేను కాలేజీ ఫీజు ఎలా చెల్లించాలి మరియు రసీదు ఎలా పొందాలి?",
         "మీరు **Accounts & Fee Section** (బ్లాక్ A, గ్రౌండ్ ఫ్లోర్, కౌంటర్ 3, సోమ–శుక్ర 10:00–3:30) వద్ద UPI/కార్డ్/DD ద్వారా లేదా అధికారిక బ్యాంక్ పోర్టల్‌లో ఫీజు చెల్లించవచ్చు. మీ రోల్ నంబర్ తీసుకువెళ్లండి. నిర్ధారణ తర్వాత మీ రసీదు **Fees** పేజీలో కనిపిస్తుంది.",
         "pay fee,payment method,receipt,upi,online fee,accounts,challan,ఫీజు,చెల్లించాలి,రసీదు",
         "Accounts & Fee Section", 25, 1, admin_id),
        ("Fees",
         "Is there a late fee penalty after the deadline?",
         "Yes. Under demo college policy, a standard late fee of **₹100 per week** may apply after the published deadline. If you have a scholarship pending, please contact the Accounts & Fee Section before the due date to avoid penalties.",
         "గడువు దాటిన తర్వాత ఆలస్య రుసుము (లేట్ ఫీజు) ఉంటుందా?",
         "అవును. డెమో కాలేజీ విధానం ప్రకారం, గడువు తేదీ తర్వాత **వారానికి ₹100** ఆలస్య రుసుము వర్తించవచ్చు. స్కాలర్‌షిప్ పెండింగ్‌లో ఉంటే, గడువుకు ముందే Accounts & Fee Section ను సంప్రదించండి.",
         "late fee,penalty,fine,scholarship,due date crossed,delay,ఆలస్య రుసుము,ఫైన్",
         "Accounts & Fee Section", 14, 1, admin_id),
        ("Exams",
         "How do I download my exam hall ticket?",
         "Hall tickets are issued by the **Examination Cell** (Block B, 1st Floor, Room 204) approximately **5 days before** the first exam. Ensure all tuition and exam fees are cleared and minimum 75% attendance is met.",
         "నేను నా ఎగ్జామ్ హాల్ టికెట్ ఎలా పొందాలి?",
         "మొదటి పరీక్షకు సుమారు **5 రోజుల ముందు** **Examination Cell** (బ్లాక్ B, 1వ అంతస్తు, రూమ్ 204) హాల్ టికెట్లను జారీ చేస్తుంది. ట్యూషన్ మరియు పరీక్షా ఫీజులు క్లియర్ చేసి, కనీసం 75% హాజరు ఉండేలా చూసుకోండి.",
         "hall ticket,admit card,attendance,75%,exam eligibility,హాల్ టికెట్,పరీక్ష",
         "Examination Cell", 17, 1, admin_id),
        ("Exams",
         "What is the minimum attendance requirement for semester exams?",
         "Students must maintain at least **75% overall attendance** across lectures and labs to appear for Semester End Examinations. Attendance between 65%–74% requires medical documentation and Principal condonation approval.",
         "సెమిస్టర్ పరీక్షలకు కనీస హాజరు ఎంత ఉండాలి?",
         "సెమిస్టర్ పరీక్షలకు హాజరు కావడానికి కనీసం **75% హాజరు** తప్పనిసరి. 65%–74% మధ్య ఉన్నవారికి మెడికల్ సర్టిఫికెట్ మరియు ప్రిన్సిపల్ అనుమతి అవసరం.",
         "attendance,minimum,percentage,shortage,condonation,medical,హాజరు",
         "Examination Cell", 15, 1, admin_id),
        ("Hostel",
         "What are the hostel mess timings?",
         "Hostel dining hall timings (Demo):\n• **Breakfast**: 7:30 AM – 8:45 AM\n• **Lunch**: 12:30 PM – 2:00 PM\n• **Evening Snacks**: 4:45 PM – 5:30 PM\n• **Dinner**: 7:30 PM – 9:00 PM",
         "హాస్టల్ మెస్ (భోజన) సమయాలు ఏమిటి?",
         "హాస్టల్ డైనింగ్ హాల్ సమయాలు (డెమో):\n• **అల్పాహారం**: ఉదయం 7:30 – 8:45\n• **మధ్యాహ్న భోజనం**: 12:30 – 2:00\n• **సాయంత్రం స్నాక్స్**: 4:45 – 5:30\n• **రాత్రి భోజనం**: 7:30 – 9:00",
         "mess,food,dining,breakfast,lunch,dinner,snacks,canteen,మెస్,భోజనం",
         "Hostel Warden Office", 12, 1, admin_id),
        ("Campus & IT",
         "How do I connect to Campus Wi-Fi?",
         "Connect to the **CampusConnect-Student** Wi-Fi network and sign in using your Roll Number and portal password. For login resets or signal issues, visit the **IT & Portal Helpdesk** (Block C, Lab 301) or email `ithelp@campusconnect.edu`.",
         "నేను క్యాంపస్ Wi-Fi కి ఎలా కనెక్ట్ కావాలి?",
         "**CampusConnect-Student** Wi-Fi నెట్‌వర్క్‌కు కనెక్ట్ అయి, మీ రోల్ నంబర్ మరియు పోర్టల్ పాస్‌వర్డ్‌తో సైన్ ఇన్ చేయండి. సమస్యల కోసం **IT & Portal Helpdesk** (బ్లాక్ C, ల్యాబ్ 301) ను సంప్రదించండి.",
         "wifi,internet,network,password,portal,login,reset,వైఫై,ఇంటర్నెట్",
         "IT & Portal Helpdesk", 16, 1, admin_id),
        ("Campus & IT",
         "How can I apply for a college bus pass or transport?",
         "Visit the Administration Office (Block A, Room 102) with a passport-size photo and College ID card to register for a bus route. Transport fees are payable per semester and shown in your **Fees** section.",
         "కాలేజీ బస్ పాస్ లేదా ట్రాన్స్‌పోర్ట్ కోసం ఎలా దరఖాస్తు చేయాలి?",
         "పాస్‌పోర్ట్ సైజు ఫోటో మరియు కాలేజీ ID కార్డ్‌తో Administration Office (బ్లాక్ A, రూమ్ 102) ను సంప్రదించండి. ట్రాన్స్‌పోర్ట్ ఫీజు మీ **Fees** పేజీలో కనిపిస్తుంది.",
         "bus,transport,route,bus pass,commute,బస్సు,పాస్",
         "Administration Office", 9, 1, admin_id),
        ("Academic",
         "What scholarships are available for students?",
         "Eligible students can apply for **State Merit Scholarship**, **Post-Matric Scholarship**, and **Institutional Academic Excellence Awards**. Submit your income certificate, caste certificate (if applicable), and latest marks memo to the Accounts & Fee Section.",
         "విద్యార్థులకు ఏ స్కాలర్‌షిప్‌లు అందుబాటులో ఉన్నాయి?",
         "అర్హులైన విద్యార్థులు **స్టేట్ మెరిట్ స్కాలర్‌షిప్**, **పోస్ట్-మెట్రిక్ స్కాలర్‌షిప్**, మరియు **ఇన్‌స్టిట్యూషనల్ ఎక్సలెన్స్ అవార్డుల** కోసం దరఖాస్తు చేసుకోవచ్చు. అవసరమైన పత్రాలను Accounts & Fee Section లో సమర్పించండి.",
         "scholarship,financial aid,merit,grant,fee reimbursement,స్కాలర్‌షిప్",
         "Accounts & Fee Section", 13, 1, admin_id),
    ]
    cur.executemany(
        """INSERT INTO faqs
           (category, question_en, answer_en, question_te, answer_te, keywords, department, hit_count, is_active, updated_by)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        faq_rows,
    )

    # 12. Sample Chat History (powers Admin Analytics charts immediately)
    sample_chats = [
        (student_rows["24DS101"], "demo-s1", "What is the last date to pay my college fee?",
         "Showed personalized pending fee deadline from DB.", None, "Fees", "en", 0.95, 1, 1, _ts(6, 2)),
        (student_rows["24DS101"], "demo-s1", "What is today's timetable?",
         "Showed Monday–Saturday schedule from DB.", None, "Timetable", "en", 0.95, 1, 1, _ts(5, 4)),
        (student_rows["24DS102"], "demo-s2", "How can I apply for a bonafide certificate?",
         "Explained online bonafide certificate request process.", 1, "Certificates", "en", 0.92, 1, 1, _ts(5, 1)),
        (student_rows["24DS103"], "demo-s3", "When are the semester examinations?",
         "Displayed upcoming semester exams from DB.", None, "Exams", "en", 0.94, 1, 1, _ts(4, 3)),
        (student_rows["24DS102"], "demo-s4", "లైబ్రరీ సమయాలు ఏమిటి?",
         "Displayed Central Library timings in Telugu.", 3, "Library", "te", 0.91, 1, 1, _ts(4, 1)),
        (student_rows["24DS104"], "demo-s5", "What are the hostel rules?",
         "Listed hostel curfew, visitors, and safety rules.", None, "Hostel", "en", 0.93, 1, 1, _ts(3, 5)),
        (student_rows["24DS101"], "demo-s6", "When is the next college holiday?",
         "Showed next holiday from Academic Calendar.", None, "Calendar", "en", 0.90, 1, 1, _ts(3, 2)),
        (student_rows["24DS105"], "demo-s7", "What documents are required for certificates?",
         "Listed required documents for Bonafide, Study, Conduct, NOC, TC.", 2, "Certificates", "en", 0.93, 1, 1, _ts(2, 6)),
        (student_rows["24CS201"], "demo-s8", "How can I contact the administration?",
         "Showed Administration Office contact details.", None, "Support", "en", 0.95, 1, 1, _ts(2, 1)),
        (student_rows["24DS103"], "demo-s9", "What is my certificate application status?",
         "Showed live certificate tracking status from DB.", None, "Certificates", "en", 0.95, 1, 1, _ts(1, 5)),
        (student_rows["24DS104"], "demo-s10", "When is the placement training workshop starting?",
         "No matching FAQ found. Directed student to Administration Office.", None, "Unanswered", "en", 0.18, 0, None, _ts(1, 3)),
        (student_rows["24DS105"], "demo-s11", "Is there a gymnasium inside the boys hostel?",
         "No matching FAQ found. Directed student to Hostel Warden Office.", None, "Unanswered", "en", 0.21, 0, None, _ts(0, 4)),
        (student_rows["24DS101"], "demo-s12", "What is the library timing?",
         "Displayed Central Library timings.", 3, "Library", "en", 0.96, 1, 1, _ts(0, 2)),
        (student_rows["24CS202"], "demo-s13", "బోనఫైడ్ సర్టిఫికెట్ కోసం నేను ఎలా దరఖాస్తు చేసుకోవాలి?",
         "Explained Bonafide application steps in Telugu.", 1, "Certificates", "te", 0.93, 1, 1, _ts(0, 1)),
    ]
    cur.executemany(
        """INSERT INTO chat_history
           (student_id, session_id, user_message, bot_response, matched_faq_id, category,
            language, confidence, is_answered, helpful, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        sample_chats,
    )

    # 13. Student Feedback
    feedback_rows = [
        (student_rows["24DS101"], "Aarav Sharma", "Chatbot", 5,
         "Loved that it pulled my exact pending fee amount and today's timetable instantly!", "Reviewed", _ts(3)),
        (student_rows["24DS102"], "Ananya Reddy", "Multilingual Support", 5,
         "Telugu FAQ answers are super helpful for my parents too. Please add more Telugu FAQs!", "New", _ts(1)),
        (student_rows["24DS103"], "Karthik Varma", "Certificates", 4,
         "Online tracking code saved me two trips to Block A.", "New", _ts(0, 6)),
    ]
    cur.executemany(
        """INSERT INTO student_feedback
           (student_id, student_name, category, rating, message, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        feedback_rows,
    )


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {Config.DATABASE_PATH}")
