# CampusConnect AI — Smart College Management & Student Support System

> **Hackathon Demo Notice:** All students, fees, schedules, announcements, certificates, and contact directories in this repository are **sample demo data** created for local hackathon demonstration.

---

## 1. Project Introduction

**CampusConnect AI** is a centralized, full-stack college management and 24/7 automated student support web application built with **Python Flask, SQLite, Bootstrap 5, JavaScript, and Chart.js**. It eliminates repetitive campus helpdesk queues by giving students instant, accurate, **database-backed** answers in **English and Telugu (తెలుగు)** — with **zero paid AI APIs required**.

---

## 2. Problem Statement

First-year and returning students repeatedly ask college administration staff the same routine questions every day:
- *What is the last date to pay my college fee?*
- *What is today's timetable?*
- *When are the semester examinations?*
- *How can I apply for a bonafide certificate and what documents are needed?*
- *What are the hostel rules and curfew timings?*
- *When is the next college holiday?*
- *What is the library timing or my certificate status?*

This causes long queues at administrative desks, delayed responses outside office hours, and wasted staff time on repetitive lookups.

---

## 3. Proposed Solution

CampusConnect AI provides:
1. **A Centralized Student Portal** covering fees, weekly timetable, exam schedules, digital certificate requests, hostel rules, announcements, academic calendar, and department contact info.
2. **A Smart Bilingual Chatbot (English & తెలుగు)** powered by Python fuzzy keyword matching, typo correction, natural phrasing detection, and **live SQLite queries** — answering from verified college records and honestly directing unknown queries to the appropriate department.
3. **An Admin Control Center** with CRUD management for every campus module, certificate approval workflows, an unanswered-question queue that converts student doubts into FAQs in one click, and **Chart.js analytics** including estimated staff time saved.

---

## 4. Technology Stack

| Layer | Technology |
|-------|------------|
| **Frontend** | HTML5, CSS3 (Navy, White & Purple theme + Dark/Light Mode), JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons, Chart.js 4.4 |
| **Backend** | Python 3.10+ (tested on Python 3.13), Flask 3.1, Werkzeug Security |
| **Database** | SQLite 3 (with `PRAGMA foreign_keys = ON` and indexed lookups) |
| **API** | RESTful JSON APIs (`/api/chat`, `/api/faqs/search`, `/api/admin/analytics`, etc.) |
| **Chatbot Engine** | Pure Python NLP-lite: typo normalization, synonym mapping, `difflib` fuzzy matching, Telugu Unicode detection, dynamic SQLite intents |
| **Security** | Werkzeug password hashing, session cookies (`HttpOnly`, `SameSite=Lax`), CSRF tokens on all mutations, parameterized SQL queries, RBAC decorators |

---

## 5. Project Architecture

```text
Browser (Responsive Bootstrap 5 + Dark/Light Mode + Floating/Full Chatbot)
       │
       ├── HTML Views (Jinja2 Templates) ◄──┐
       └── REST Fetch APIs (JSON + CSRF) ◄──┤
                                            ▼
                              Flask Application (app.py)
                    ┌───────────────────────┼───────────────────────┐
                    ▼                       ▼                       ▼
             Auth & RBAC           Smart Chatbot Engine     Admin Analytics
          (Student / Admin)           (chatbot.py)         (Chart.js + KPIs)
                    │                       │                       │
                    └───────────────────────┼───────────────────────┘
                                            ▼
                             SQLite Database (database.py)
                       data/campusconnect.db (13 tables + FKs)
```

---

## 6. Folder Structure

```text
CampusConnect-AI/
├── app.py                     # Main Flask routes, RBAC, CSRF, and REST APIs
├── config.py                  # App config, persistent secret key, analytics assumptions
├── database.py                # SQLite schema (13 tables) & realistic demo seed data
├── chatbot.py                 # English/Telugu smart fuzzy + dynamic-DB chatbot
├── requirements.txt           # Python dependencies (Flask, Werkzeug)
├── README.md                  # Project documentation
├── HACKATHON_PRESENTATION.md  # Pitch, 3-minute speech, live demo script & judge Q&A
├── data/                      # Auto-created SQLite DB & local secret key
│   └── campusconnect.db
├── static/
│   ├── css/style.css          # Custom navy/white/purple theme & dark mode
│   ├── js/main.js             # Theme toggle, sidebar drawer, loader, safe markdown
│   ├── js/chatbot.js          # Full-page & floating widget chatbot + FAQ search
│   ├── js/admin_charts.js     # Chart.js analytics dashboard
│   └── img/logo.svg           # Custom SVG branding logo
└── templates/
    ├── base.html              # Responsive sidebar shell + floating chatbot widget
    ├── index.html             # Public landing page
    ├── login.html             # Tabbed Student & Admin login
    ├── register.html          # Student registration
    ├── student_dashboard.html # Student KPIs, deadline reminders, today's timetable
    ├── chatbot.html           # Full-page EN/TE chatbot & smart FAQ search
    ├── fees.html              # Fee details, deadlines & simulated demo payment
    ├── timetable.html         # Weekly timetable filterable by dept/sem/section
    ├── exams.html             # Examination schedule
    ├── certificates.html      # Certificate requests, required docs & tracking
    ├── hostel.html            # Hostel rules & warden contact
    ├── announcements.html     # College announcements
    ├── calendar.html          # Academic calendar & holidays
    ├── profile.html           # Profile edit & secure password change
    ├── contact.html           # Contact directory & student feedback system
    ├── admin_dashboard.html   # Full admin CRUD console + Chart.js analytics
    └── error.html             # Friendly 403/404/500 error pages
```

---

## 7. Database Design (13 Normalized Tables)

1. `students` — Student accounts (`id` PK, `roll_number` UNIQUE, `email` UNIQUE, `password_hash`, department, semester, section, hostel details).
2. `admins` — Authorized administrator accounts (`id` PK, `username` UNIQUE, `email` UNIQUE, `password_hash`, role, department).
3. `faqs` — Bilingual English/Telugu FAQs with keywords, department, hit counters, and `updated_by` FK → `admins(id)`.
4. `fees` — Personalized fee records with `student_id` FK → `students(id)`, amount, paid amount, due date, status (`Paid/Pending/Partial/Overdue`), receipt no.
5. `timetables` — Class schedules indexed by department, semester, section, and weekday.
6. `examinations` — Semester end & practical exam dates, times, codes, and rooms.
7. `announcements` — Pinned/priority notices with `created_by` FK → `admins(id)`.
8. `hostel_rules` — Categorized rules with severity (`Standard/Important/Strict`).
9. `certificate_requests` — Digital applications with unique `tracking_code`, `student_id` FK → `students(id)`, `reviewed_by` FK → `admins(id)`, required documents, and status.
10. `chat_history` — Full conversation logs with `student_id` FK, `matched_faq_id` FK, language, confidence, answered flag, and helpful rating.
11. `academic_calendar` — Holidays, exams, deadlines, events, and academic dates.
12. `support_info` — Admin-editable college department contact directory.
13. `student_feedback` — Ratings (1–5) and suggestions linked optionally to `students(id)`.

---

## 8. Installation & Setup

### Prerequisites
- Python 3.10+ (Python 3.13 verified)
- `pip`

### Commands (Windows PowerShell)

```powershell
# 1. Navigate to the project folder
cd C:\Users\USER\Downloads\CampusConnect-AI

# 2. (Optional if .venv already exists) Create virtual environment
python -m venv .venv

# 3. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 4. Install dependencies
pip install -r requirements.txt

# 5. Start the application (auto-creates & seeds SQLite DB on first run)
python app.py
```

Open your browser at: **`http://127.0.0.1:5000`**

---

## 9. Demo Login Credentials (Local Testing Only)

| Role | Login Field | Password | Notes |
|------|-------------|----------|-------|
| **Student 1** | Roll No: `24DS101` (or `aarav.ds@campusconnect.edu`) | `Student@123` | Has partial fee, pending exam fee, hostel room, 2 certificate requests |
| **Student 2** | Roll No: `24DS102` (or `ananya.ds@campusconnect.edu`) | `Student@123` | Has hostel fee partial & approved study certificate |
| **Admin** | Username: `admin` (or `admin@campusconnect.edu`) | `Admin@123` | Full access to Analytics, CRUD, Certificate approvals & Unanswered queue |

---

## 10. Key Features Implemented

- ✅ Modern Navy Blue, White & Purple responsive UI with **Light & Dark Mode**
- ✅ Responsive collapsible sidebar navigation + floating 24/7 chatbot widget
- ✅ Secure Student Registration, Student Login, Admin Login & Password Change
- ✅ Student Dashboard with KPI cards, **deadline reminders**, today's timetable & announcements
- ✅ **Smart Bilingual Chatbot (English & తెలుగు)** with typo tolerance, quick replies, typing animation, thumbs up/down feedback, conversation history & zero paid APIs
- ✅ Live dynamic database answers for personal fees, today's timetable, exams, holidays, certificate tracking status, hostel rules & contacts
- ✅ Smart FAQ Search (`/chatbot`)
- ✅ Fee Details with safe **Simulate Demo Payment** receipt generation
- ✅ Weekly Timetable filterable by Department, Semester & Section
- ✅ Digital Certificate Request submission with required-document preview & live tracking codes
- ✅ Hostel Rules, College Announcements, Academic Calendar & Student Feedback system
- ✅ Complete Admin Dashboard with **Chart.js Analytics**, estimated staff time saved (with clearly stated assumption: `4.5 min/answered query`), Unanswered Questions → 1-click FAQ publishing, and full CRUD management
- ✅ Security hardening: CSRF tokens, parameterized SQL queries, Werkzeug password hashing, XSS-safe markdown escaping, security headers, and RBAC

---

## 11. Future Scope

- Integrate optional RAG/LLM hybrid mode for open-ended academic advising
- SMS / WhatsApp / Email notifications for fee deadlines & certificate approvals
- Live payment gateway integration (Razorpay / Stripe test mode)
- QR-code verified downloadable PDF certificates
- Attendance & internal marks module with early-warning analytics
- Additional regional languages (Hindi, Tamil, Kannada)

---

## 12. Troubleshooting

- **PowerShell blocks `Activate.ps1`**: Run `.\.venv\Scripts\python.exe app.py` directly, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- **Port 5000 already in use**: Close any existing Flask process or change `port=5000` to `port=5001` at the bottom of `app.py`.
- **Reset demo database**: Delete `data\campusconnect.db` and restart `python app.py` to regenerate fresh sample data.
- **Bootstrap icons/fonts missing offline**: Ensure internet access for CDN assets (Bootstrap 5, Chart.js, Google Fonts). Core layout, colors, and chatbot still work smoothly.
