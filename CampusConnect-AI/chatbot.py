"""
CampusConnect AI - Smart Rule, Fuzzy-Keyword & Dynamic-DB Chatbot Engine
Works 100% locally with ZERO paid AI APIs.
Supports English & Telugu, typo correction, natural phrasing, dynamic DB lookup,
and honest department-directed fallbacks.
"""

import re
import difflib
from datetime import datetime, timedelta
from database import get_connection

# Common spelling mistakes & informal aliases mapped to clean canonical tokens
TYPO_MAP = {
    "feez": "fee", "fees": "fee", "fess": "fee", "fe": "fee", "tution": "tuition",
    "exm": "exam", "exms": "exam", "exmas": "exam", "examinations": "exam",
    "examination": "exam", "exams": "exam", "examm": "exam", "semister": "semester",
    "sem": "semester", "timetable": "timetable", "timetabl": "timetable",
    "timtable": "timetable", "timetble": "timetable", "tt": "timetable",
    "schedual": "schedule", "schedul": "schedule", "shedule": "schedule",
    "bonafied": "bonafide", "bonafid": "bonafide", "bonofide": "bonafide",
    "certifcate": "certificate", "certficate": "certificate", "cert": "certificate",
    "certificates": "certificate", "cerificate": "certificate",
    "libary": "library", "librry": "library", "lib": "library", "timings": "timing",
    "timing": "timing", "hostal": "hostel", "hostle": "hostel", "hstl": "hostel",
    "curfew": "curfew", "holidy": "holiday", "holydays": "holiday", "holidays": "holiday",
    "vacation": "holiday", "adminstration": "administration", "admin": "administration",
    "contct": "contact", "contat": "contact", "phne": "phone", "no": "number",
    "doc": "document", "docs": "document", "documents": "document", "documnts": "document",
    "requird": "required", "require": "required", "req": "required",
    "stat": "status", "staus": "status", "track": "status", "tracking": "status",
    "applicaton": "application", "aply": "apply", "todays": "today", "tday": "today",
    "tomorow": "tomorrow", "tmrw": "tomorrow", "calender": "calendar",
    "announcment": "announcement", "announcements": "announcement", "notce": "notice",
    "notices": "notice", "scolarship": "scholarship", "scholarships": "scholarship",
    "attandance": "attendance", "attendence": "attendance", "attendnce": "attendance",
    "wi-fi": "wifi", "wfi": "wifi", "ruels": "rule", "rules": "rule", "ruls": "rule",
}

STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "to", "for", "of", "in", "on", "at",
    "me", "my", "i", "we", "you", "your", "it", "this", "that", "can", "could", "would",
    "please", "tell", "give", "know", "about", "what", "when", "where", "how", "who",
    "which", "do", "does", "did", "have", "has", "will", "be", "from", "with", "and", "or",
}

TELUGU_REGEX = re.compile(r"[\u0C00-\u0C7F]")

# Suggested starter prompts for quick replies
SUGGESTED_QUESTIONS_EN = [
    "What is the last date to pay my college fee?",
    "What is today's timetable?",
    "When are the semester examinations?",
    "How can I apply for a bonafide certificate?",
    "What are the hostel rules?",
    "When is the next college holiday?",
    "What is my certificate application status?",
    "What is the library timing?",
]

SUGGESTED_QUESTIONS_TE = [
    "బోనఫైడ్ సర్టిఫికెట్ కోసం నేను ఎలా దరఖాస్తు చేసుకోవాలి?",
    "లైబ్రరీ సమయాలు ఏమిటి?",
    "ఫీజు చెల్లించడానికి చివరి తేదీ ఎప్పుడు?",
    "నేటి టైమ్ టేబుల్ ఏమిటి?",
    "హాస్టల్ నియమాలు ఏమిటి?",
    "తదుపరి కాలేజీ సెలవు ఎప్పుడు?",
]


def detect_language(text: str, preferred_lang: str = "auto") -> str:
    """Detect Telugu script automatically or respect user's toggle."""
    if TELUGU_REGEX.search(text):
        return "te"
    if preferred_lang in ("en", "te"):
        return preferred_lang
    return "en"


def normalize_tokens(text: str) -> list[str]:
    """Lowercase, strip punctuation, fix common typos, drop stopwords."""
    cleaned = re.sub(r"[^\w\s\u0C00-\u0C7F]", " ", text.lower())
    raw_tokens = [t.strip() for t in cleaned.split() if t.strip()]
    vocab = set(TYPO_MAP.values())
    normalized = []
    for tok in raw_tokens:
        if tok in TYPO_MAP:
            tok = TYPO_MAP[tok]
        elif tok.isascii() and len(tok) >= 4 and tok not in STOPWORDS:
            close = difflib.get_close_matches(tok, vocab, n=1, cutoff=0.78)
            if close:
                tok = close[0]
        if tok not in STOPWORDS:
            normalized.append(tok)
    return normalized


def _format_date(date_str: str) -> str:
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%d %b %Y (%a)")
    except (ValueError, TypeError):
        return str(date_str)


def _match_intent(raw_lower: str, tokens: set[str], lang: str):
    """Detect dynamic database intents using English + Telugu cues."""
    # Greetings
    greeting_words = {"hi", "hello", "hey", "namaste", "good morning", "good afternoon", "good evening", "నమస్కారం", "హాయ్", "హలో"}
    if raw_lower.strip("!?., ") in greeting_words or (
        len(tokens) <= 2 and any(g in tokens for g in {"hi", "hello", "hey", "namaste", "నమస్కారం", "హాయ్", "హలో"})
    ):
        return "greeting"

    # Gratitude / Bye
    if raw_lower.strip("!?., ") in {"thanks", "thank you", "thx", "bye", "goodbye", "ధన్యవాదాలు"}:
        return "thanks"

    # Certificate status (specific — check before general certificate FAQ!)
    if (
        (("certificate" in tokens or "bonafide" in tokens or "application" in tokens or "సర్టిఫికెట్" in raw_lower)
         and ("status" in tokens or "track" in tokens or "pending" in tokens or "approved" in tokens or "ready" in tokens or "స్థితి" in raw_lower))
        or "cert-20" in raw_lower
    ):
        return "certificate_status"

    # Today's or tomorrow's timetable
    if (
        any(w in tokens for w in {"timetable", "class", "classes", "lecture", "period", "routine"})
        or any(w in raw_lower for w in ["టైమ్ టేబుల్", "టైం టేబుల్", "తరగతులు", "నేటి క్లాస్", "today's timetable", "todays timetable"])
    ):
        return "timetable"

    # Fee deadline / fee status
    if (
        any(w in tokens for w in {"fee", "tuition", "payment", "pay", "due", "deadline", "balance", "challan"})
        or any(w in raw_lower for w in ["ఫీజు", "చివరి తేదీ", "చెల్లించ"])
    ) and not any(w in tokens for w in {"late", "penalty", "fine", "method", "upi", "scholarship", "how"}):
        return "fee_deadline"

    # Exams schedule
    if (
        any(w in tokens for w in {"exam", "semester", "mid", "practical", "test"})
        or any(w in raw_lower for w in ["పరీక్ష", "పరీక్షలు", "ఎగ్జామ్"])
    ) and not any(w in tokens for w in {"hall", "ticket", "admit", "attendance", "75", "minimum"}):
        return "exams"

    # Next holiday / academic calendar
    if (
        any(w in tokens for w in {"holiday", "vacation", "calendar", "festival", "closed", "leave", "event"})
        or any(w in raw_lower for w in ["సెలవు", "సెలవులు", "క్యాలెండర్", "పండుగ"])
    ):
        return "holiday"

    # Hostel rules (general rules / curfew / visitors / safety)
    if (
        any(w in tokens for w in {"hostel", "curfew", "warden", "visitor", "gatepass", "hostelrule"})
        or any(w in raw_lower for w in ["హాస్టల్", "నియమాలు", "కర్ఫ్యూ"])
    ) and not any(w in tokens for w in {"mess", "food", "breakfast", "lunch", "dinner", "gym", "gymnasium"}):
        return "hostel_rules"

    # Contact administration / staff
    if (
        any(w in tokens for w in {"contact", "phone", "email", "office", "number", "reach", "helpdesk", "administration"})
        or any(w in raw_lower for w in ["సంప్రదించ", "ఫోన్", "నెంబర్", "ఆఫీస్", "అడ్మినిస్ట్రేషన్"])
    ):
        return "contact_admin"

    # Latest announcements
    if (
        any(w in tokens for w in {"announcement", "notice", "news", "update", "updates"})
        or any(w in raw_lower for w in ["ప్రకటన", "నోటీస్"])
    ):
        return "announcements"

    return None


def _handle_dynamic_intent(intent: str, raw_message: str, lang: str, student: dict | None, conn):
    """Fetch LIVE answers from SQLite. Never invent college facts."""
    today = datetime.now().strftime("%Y-%m-%d")

    if intent == "greeting":
        name = f" **{student['full_name'].split()[0]}**" if student else ""
        if lang == "te":
            reply = (
                f"నమస్కారం{name}! 👋 నేను **CampusConnect AI**, మీ 24/7 స్టూడెంట్ సపోర్ట్ అసిస్టెంట్.\n\n"
                "ఫీజు గడువు తేదీలు, టైమ్ టేబుల్, పరీక్షలు, సర్టిఫికెట్లు, హాస్టల్ నియమాలు, "
                "సెలవులు లేదా లైబ్రరీ సమయాల గురించి నన్ను ఏదైనా అడగండి!"
            )
            return reply, "Greeting", 1.0, SUGGESTED_QUESTIONS_TE[:4], []
        reply = (
            f"Hello{name}! 👋 I'm **CampusConnect AI**, your 24/7 student support assistant.\n\n"
            "You can ask me about fee deadlines, today's timetable, semester exams, "
            "bonafide certificates, hostel rules, holidays, library timings, or contact info!"
        )
        return reply, "Greeting", 1.0, SUGGESTED_QUESTIONS_EN[:4], []

    if intent == "thanks":
        if lang == "te":
            return "మీకు సహాయం చేసినందుకు సంతోషం! 😊 ఇంకా ఏమైనా సందేహాలు ఉంటే ఎప్పుడైనా అడగండి.", "General", 1.0, SUGGESTED_QUESTIONS_TE[:3], []
        return "Happy to help! 😊 Feel free to ask anytime—I'm available 24/7. Good luck with your studies!", "General", 1.0, SUGGESTED_QUESTIONS_EN[:3], []

    if intent == "fee_deadline":
        if student:
            rows = conn.execute(
                """SELECT fee_type, amount, paid_amount, due_date, status
                   FROM fees WHERE student_id = ?
                   ORDER BY CASE WHEN status='Overdue' THEN 0 WHEN status='Pending' THEN 1 WHEN status='Partial' THEN 2 ELSE 3 END, due_date ASC""",
                (student["id"],),
            ).fetchall()
            if rows:
                unpaid = [r for r in rows if r["status"] != "Paid"]
                if unpaid:
                    lines = []
                    for r in unpaid:
                        bal = max(0, r["amount"] - r["paid_amount"])
                        lines.append(
                            f"• **{r['fee_type']}** — Balance: **₹{bal:,.0f}** | Due: **{_format_date(r['due_date'])}** (`{r['status']}`)"
                        )
                    header = (
                        f"**{student['full_name']}** గారి పెండింగ్ ఫీజు వివరాలు (డెమో డేటా):"
                        if lang == "te"
                        else f"Here are your current pending fee deadlines, **{student['full_name'].split()[0]}**:"
                    )
                    footer = (
                        "\n\nఫీజు చెల్లింపు & రసీదుల కోసం **Fees** పేజీని చూడండి."
                        if lang == "te"
                        else "\n\nVisit **Fees** for full breakdown and receipt numbers, or ask *\"How can I pay my fee?\"*"
                    )
                    return header + "\n" + "\n".join(lines) + footer, "Fees", 0.96, ["How can I pay my college fees?", "Is there a late fee penalty?"], [{"label": "Open Fees Page", "url": "/fees"}]
                else:
                    msg = (
                        "🎉 అభినందనలు! మీ అన్ని ఫీజులు చెల్లించబడ్డాయి."
                        if lang == "te"
                        else "🎉 Great news! All your recorded fees in the demo system are marked as **Paid**."
                    )
                    return msg, "Fees", 0.96, ["What is today's timetable?"], [{"label": "View Receipts", "url": "/fees"}]

        # Guest or student without records: show next general deadline from DB
        row = conn.execute(
            """SELECT title, start_date, description FROM academic_calendar
               WHERE event_type = 'Deadline' AND start_date >= ?
               ORDER BY start_date ASC LIMIT 1""",
            (today,),
        ).fetchone()
        if row:
            if lang == "te":
                msg = f"రాబోయే ఫీజు గడువు: **{row['title']}** — **{_format_date(row['start_date'])}**.\n{row['description']}\n\nమీ వ్యక్తిగత ఫీజు బ్యాలెన్స్ చూడటానికి దయచేసి లాగిన్ అవ్వండి."
            else:
                msg = f"The next published deadline is **{row['title']}** on **{_format_date(row['start_date'])}**.\n{row['description']}\n\n💡 *Log in as a student to see your personal fee balance and receipts.*"
            return msg, "Fees", 0.92, ["How can I pay my college fees?", "Is there a late fee penalty?"], [{"label": "Student Login", "url": "/login"}]
        return None

    if intent == "timetable":
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        target_dt = datetime.now() + (timedelta(days=1) if "tomorrow" in raw_message.lower() or "రేపు" in raw_message else timedelta(days=0))
        requested_day = None
        for d in days:
            if d.lower() in raw_message.lower():
                requested_day = d
                break
        day_name = requested_day or target_dt.strftime("%A")

        dept = student["department"] if student else "B.Tech Data Science"
        sem = student["semester"] if student else 1
        sec = student["section"] if student else "A"

        if day_name == "Sunday" and not requested_day:
            msg = (
                "ఈరోజు **ఆదివారం** — రెగ్యులర్ క్లాసులు లేవు! 😊 **సోమవారం** షెడ్యూల్ చూడటానికి Timetable పేజీని తెరవండి."
                if lang == "te"
                else "Today is **Sunday** — no regular classes scheduled! 😊 Check Monday's schedule on the Timetable page."
            )
            return msg, "Timetable", 0.95, ["Monday timetable", "When is the next college holiday?"], [{"label": "Open Timetable", "url": "/timetable"}]

        rows = conn.execute(
            """SELECT period_number, start_time, end_time, subject, faculty, room
               FROM timetables
               WHERE department = ? AND semester = ? AND section = ? AND day_of_week = ?
               ORDER BY period_number ASC""",
            (dept, sem, sec, day_name),
        ).fetchall()
        if not rows and day_name != "Sunday":
            rows = conn.execute(
                """SELECT period_number, start_time, end_time, subject, faculty, room
                   FROM timetables WHERE day_of_week = ? ORDER BY period_number ASC LIMIT 5""",
                (day_name,),
            ).fetchall()

        if rows:
            lines = [
                f"• **P{r['period_number']}** ({r['start_time']}–{r['end_time']}): **{r['subject']}** — {r['faculty']} | Room `{r['room']}`"
                for r in rows
            ]
            label = f"{dept} (Sem {sem}, Sec {sec})"
            header = (
                f"**{day_name}** టైమ్ టేబుల్ — {label}:"
                if lang == "te"
                else f"**{day_name}'s Timetable** for *{label}*:"
            )
            return header + "\n" + "\n".join(lines), "Timetable", 0.96, ["When are the semester examinations?", "What is the library timing?"], [{"label": "Full Weekly Timetable", "url": "/timetable"}]

        return (
            f"No timetable records were found for **{day_name}** in `{dept} Sem {sem} Sec {sec}`. Please check with the Administration Office or view the Timetable page.",
            "Timetable", 0.75, ["How can I contact the administration?"], [{"label": "Open Timetable", "url": "/timetable"}]
        )

    if intent == "exams":
        dept = student["department"] if student else "B.Tech Data Science"
        sem = student["semester"] if student else 1
        rows = conn.execute(
            """SELECT subject_code, subject_name, exam_type, exam_date, start_time, end_time, room
               FROM examinations
               WHERE department = ? AND semester = ? AND exam_date >= ?
               ORDER BY exam_date ASC LIMIT 6""",
            (dept, sem, today),
        ).fetchall()
        if not rows:
            rows = conn.execute(
                """SELECT subject_code, subject_name, exam_type, exam_date, start_time, end_time, room
                   FROM examinations WHERE exam_date >= ? ORDER BY exam_date ASC LIMIT 6""",
                (today,),
            ).fetchall()
        if rows:
            lines = [
                f"• **{_format_date(r['exam_date'])}** | `{r['subject_code']}` **{r['subject_name']}** ({r['exam_type']}) — {r['start_time']}–{r['end_time']} | {r['room']}"
                for r in rows
            ]
            header = (
                "రాబోయే సెమిస్టర్ పరీక్షల షెడ్యూల్ (డెమో డేటా):"
                if lang == "te"
                else f"Upcoming Examination Schedule for *{dept} (Sem {sem})*:"
            )
            return header + "\n" + "\n".join(lines), "Exams", 0.96, ["How do I download my exam hall ticket?", "What is the minimum attendance requirement?"], [{"label": "View Exam Schedule", "url": "/exams"}]
        return None

    if intent == "holiday":
        rows = conn.execute(
            """SELECT title, start_date, end_date, description FROM academic_calendar
               WHERE event_type = 'Holiday' AND start_date >= ?
               ORDER BY start_date ASC LIMIT 3""",
            (today,),
        ).fetchall()
        if rows:
            lines = []
            for r in rows:
                rng = _format_date(r["start_date"])
                if r["end_date"] and r["end_date"] != r["start_date"]:
                    rng += f" to {_format_date(r['end_date'])}"
                lines.append(f"• **{r['title']}** — {rng}\n  _{r['description']}_")
            header = (
                "రాబోయే కాలేజీ సెలవులు:"
                if lang == "te"
                else "Upcoming College Holidays (from the Academic Calendar):"
            )
            return header + "\n" + "\n".join(lines), "Calendar", 0.95, ["When are the semester examinations?", "What is the last date to pay my college fee?"], [{"label": "Academic Calendar", "url": "/calendar"}]
        return None

    if intent == "certificate_status":
        if not student:
            msg = (
                "మీ సర్టిఫికెట్ దరఖాస్తు స్థితిని చూడటానికి దయచేసి ముందుగా **Student Login** చేయండి."
                if lang == "te"
                else "To view your personal certificate application status securely, please **log in to your student account** first."
            )
            return msg, "Certificates", 0.92, ["How can I apply for a bonafide certificate?", "What documents are required for certificates?"], [{"label": "Student Login", "url": "/login"}]

        rows = conn.execute(
            """SELECT tracking_code, certificate_type, status, admin_remarks, requested_at
               FROM certificate_requests WHERE student_id = ?
               ORDER BY requested_at DESC""",
            (student["id"],),
        ).fetchall()
        if rows:
            lines = []
            for r in rows:
                rem = f" — *{r['admin_remarks']}*" if r["admin_remarks"] else ""
                lines.append(f"• `{r['tracking_code']}` **{r['certificate_type']}**: **{r['status']}**{rem}")
            header = (
                f"**{student['full_name']}** గారి సర్టిఫికెట్ దరఖాస్తుల స్థితి:"
                if lang == "te"
                else f"Here is the live status of your certificate applications, **{student['full_name'].split()[0]}**:"
            )
            return header + "\n" + "\n".join(lines), "Certificates", 0.97, ["What documents are required for certificates?", "How can I apply for a bonafide certificate?"], [{"label": "Track / Apply Certificates", "url": "/certificates"}]
        msg = (
            "మీరు ఇంకా ఏ సర్టిఫికెట్ కోసం దరఖాస్తు చేయలేదు. **Certificates** పేజీలో కొత్త దరఖాస్తు సమర్పించండి."
            if lang == "te"
            else "You haven't submitted any certificate requests yet. You can apply online anytime on the **Certificates** page!"
        )
        return msg, "Certificates", 0.94, ["How can I apply for a bonafide certificate?"], [{"label": "Apply for Certificate", "url": "/certificates"}]

    if intent == "hostel_rules":
        rows = conn.execute(
            "SELECT rule_title, rule_description, severity FROM hostel_rules ORDER BY CASE severity WHEN 'Strict' THEN 0 WHEN 'Important' THEN 1 ELSE 2 END LIMIT 5"
        ).fetchall()
        if rows:
            lines = [f"• **{r['rule_title']}** (`{r['severity']}`): {r['rule_description']}" for r in rows]
            header = (
                "ప్రధాన హాస్టల్ నియమాలు (డెమో డేటా):"
                if lang == "te"
                else "Key Hostel Rules & Guidelines:"
            )
            return header + "\n" + "\n".join(lines), "Hostel", 0.94, ["What are the hostel mess timings?", "How can I contact the administration?"], [{"label": "All Hostel Rules", "url": "/hostel"}]
        return None

    if intent == "contact_admin":
        rows = conn.execute(
            "SELECT department_name, phone, email, office_location, timings FROM support_info ORDER BY id ASC LIMIT 5"
        ).fetchall()
        if rows:
            lines = [
                f"• **{r['department_name']}**: {r['phone']} | `{r['email']}` | {r['office_location']} ({r['timings']})"
                for r in rows
            ]
            header = (
                "కాలేజీ అడ్మినిస్ట్రేషన్ మరియు ముఖ్య విభాగాల సంప్రదింపు వివరాలు:"
                if lang == "te"
                else "Here are the official contact details for college departments (Demo Data):"
            )
            return header + "\n" + "\n".join(lines), "Support", 0.96, ["How can I apply for a bonafide certificate?", "What is the library timing?"], [{"label": "Full Contact Directory", "url": "/contact"}]
        return None

    if intent == "announcements":
        rows = conn.execute(
            "SELECT title, category, priority, content FROM announcements ORDER BY pinned DESC, created_at DESC LIMIT 3"
        ).fetchall()
        if rows:
            lines = [f"• **[{r['category']}] {r['title']}** ({r['priority']}): {r['content']}" for r in rows]
            header = (
                "తాజా కాలేజీ ప్రకటనలు:"
                if lang == "te"
                else "Latest College Announcements:"
            )
            return header + "\n" + "\n".join(lines), "Announcements", 0.95, ["When are the semester examinations?"], [{"label": "All Announcements", "url": "/announcements"}]
        return None

    return None


def _score_faq(user_msg: str, tokens: list[str], faq) -> float:
    """Compute similarity score combining keywords, content-token overlap, and Telugu/English text."""
    msg_lower = user_msg.lower()
    token_set = set(tokens)
    if not token_set:
        return 0.0

    # Keyword score (with word-boundary matching for short ASCII keywords)
    keywords = [k.strip().lower() for k in (faq["keywords"] or "").split(",") if k.strip()]
    kw_hits = 0.0
    for kw in keywords:
        if " " in kw:
            if kw in msg_lower:
                kw_hits += 1.4
        elif not kw.isascii():
            # Telugu/Unicode substring match
            if kw in msg_lower:
                kw_hits += 1.2
        elif kw in token_set:
            kw_hits += 1.0
        elif len(kw) >= 4:
            if any(difflib.SequenceMatcher(None, kw, t).ratio() >= 0.80 for t in token_set):
                kw_hits += 0.85

    kw_score = min(1.0, kw_hits / 1.8) if keywords else 0.0

    # Content-token overlap (stopwords already removed)
    q_en = (faq["question_en"] or "").lower()
    q_te = (faq["question_te"] or "").lower()
    q_tokens_en = set(normalize_tokens(q_en))
    q_tokens_te = set(normalize_tokens(q_te))
    overlap_en = (len(token_set & q_tokens_en) / max(1, len(q_tokens_en))) if q_tokens_en else 0.0
    overlap_te = (len(token_set & q_tokens_te) / max(1, len(q_tokens_te))) if q_tokens_te else 0.0
    overlap = max(overlap_en, overlap_te)

    # Guard against false positives when zero keywords AND zero content words match
    if kw_hits == 0 and overlap < 0.34:
        return 0.0

    # Phrase similarity only boosts real matches
    sim_en = difflib.SequenceMatcher(None, msg_lower, q_en).ratio() if (q_en and (kw_hits > 0 or overlap_en >= 0.34)) else 0.0
    sim_te = difflib.SequenceMatcher(None, msg_lower, q_te).ratio() if (q_te and (kw_hits > 0 or overlap_te >= 0.34)) else 0.0

    return max(
        0.58 * kw_score + 0.25 * overlap + 0.17 * sim_en,
        0.52 * kw_score + 0.25 * overlap + 0.23 * sim_te,
    )


def process_chat_message(message: str, session_id: str, student: dict | None = None, preferred_lang: str = "auto") -> dict:
    """Main entry point called by /api/chat. Stores conversation in SQLite."""
    clean_msg = (message or "").strip()
    if not clean_msg:
        return {"error": "Please enter a question."}
    if len(clean_msg) > 500:
        clean_msg = clean_msg[:500]

    lang = detect_language(clean_msg, preferred_lang)
    tokens = normalize_tokens(clean_msg)
    token_set = set(tokens)
    raw_lower = clean_msg.lower()

    conn = get_connection()
    try:
        # Step 1: Try dynamic DB intent
        intent = _match_intent(raw_lower, token_set, lang)
        matched_faq_id = None
        is_answered = 1
        actions = []
        suggestions = SUGGESTED_QUESTIONS_TE[:4] if lang == "te" else SUGGESTED_QUESTIONS_EN[:4]

        dynamic_res = _handle_dynamic_intent(intent, clean_msg, lang, student, conn) if intent else None
        if dynamic_res:
            bot_reply, category, confidence, suggestions, actions = dynamic_res
        else:
            # Step 2: Score active FAQs from DB
            faqs = conn.execute("SELECT * FROM faqs WHERE is_active = 1").fetchall()
            best_faq = None
            best_score = 0.0
            for faq in faqs:
                score = _score_faq(clean_msg, tokens, faq)
                if score > best_score:
                    best_score = score
                    best_faq = faq

            if best_faq and best_score >= 0.44:
                matched_faq_id = best_faq["id"]
                category = best_faq["category"]
                confidence = round(min(0.99, best_score), 2)
                if lang == "te" and best_faq["answer_te"]:
                    bot_reply = best_faq["answer_te"]
                else:
                    bot_reply = best_faq["answer_en"]

                # Increment hit count
                conn.execute("UPDATE faqs SET hit_count = hit_count + 1 WHERE id = ?", (matched_faq_id,))
                if category == "Certificates":
                    actions.append({"label": "Open Certificates Portal", "url": "/certificates"})
                elif category == "Fees":
                    actions.append({"label": "Open Fees Page", "url": "/fees"})
                elif category == "Hostel":
                    actions.append({"label": "View Hostel Rules", "url": "/hostel"})

                # Related suggestions from other FAQs
                related = conn.execute(
                    "SELECT question_en, question_te FROM faqs WHERE id != ? AND is_active = 1 ORDER BY hit_count DESC LIMIT 3",
                    (matched_faq_id,),
                ).fetchall()
                suggestions = [
                    (r["question_te"] if (lang == "te" and r["question_te"]) else r["question_en"])
                    for r in related
                ]
            else:
                # Step 3: Honest fallback directing student to the right department (never invent!)
                is_answered = 0
                category = "Unanswered"
                confidence = round(best_score, 2)
                dept_guess = "Administration Office"
                if any(w in token_set for w in {"hostel", "room", "mess", "gym", "warden"}):
                    dept_guess = "Hostel Warden Office"
                elif any(w in token_set for w in {"exam", "marks", "result", "revaluation", "gpa", "cgpa"}):
                    dept_guess = "Examination Cell"
                elif any(w in token_set for w in {"fee", "refund", "scholarship", "bank"}):
                    dept_guess = "Accounts & Fee Section"
                elif any(w in token_set for w in {"book", "library", "journal"}):
                    dept_guess = "Central Library"
                elif any(w in token_set for w in {"wifi", "login", "password", "portal"}):
                    dept_guess = "IT & Portal Helpdesk"

                dept = conn.execute(
                    "SELECT department_name, email, phone, office_location, timings FROM support_info WHERE department_name = ?",
                    (dept_guess,),
                ).fetchone()
                if not dept:
                    dept = conn.execute("SELECT department_name, email, phone, office_location, timings FROM support_info LIMIT 1").fetchone()

                if lang == "te":
                    bot_reply = (
                        "క్షమించండి, ఈ ప్రశ్నకు నా డేటాబేస్‌లో ఖచ్చితమైన సమాధానం ప్రస్తుతం అందుబాటులో లేదు. నేను తప్పుడు సమాచారం ఇవ్వను.\n\n"
                        f"దయచేసి **{dept['department_name']}** ను సంప్రదించండి:\n"
                        f"• ఫోన్: **{dept['phone']}**\n"
                        f"• ఈమెయిల్: `{dept['email']}`\n"
                        f"• స్థలం: {dept['office_location']} ({dept['timings']})\n\n"
                        "మీ ప్రశ్నను అడ్మిన్ సమీక్ష కోసం సేవ్ చేశాను."
                    )
                else:
                    bot_reply = (
                        "I'm sorry — I don't have a verified answer for that in the college database yet, and I never want to guess college policies.\n\n"
                        f"Please contact the **{dept['department_name']}**:\n"
                        f"• Phone: **{dept['phone']}**\n"
                        f"• Email: `{dept['email']}`\n"
                        f"• Location: {dept['office_location']} ({dept['timings']})\n\n"
                        "I've logged your question so our administration team can add it to the FAQ!"
                    )
                actions = [{"label": "Contact Directory & Feedback", "url": "/contact"}]

        # Persist conversation in chat_history
        cur = conn.execute(
            """INSERT INTO chat_history
               (student_id, session_id, user_message, bot_response, matched_faq_id,
                category, language, confidence, is_answered)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                student["id"] if student else None,
                session_id,
                clean_msg,
                bot_reply,
                matched_faq_id,
                category,
                lang,
                confidence,
                is_answered,
            ),
        )
        chat_id = cur.lastrowid
        conn.commit()

        return {
            "chat_id": chat_id,
            "reply": bot_reply,
            "category": category,
            "language": lang,
            "confidence": confidence,
            "is_answered": bool(is_answered),
            "suggestions": suggestions,
            "actions": actions,
            "timestamp": datetime.now().strftime("%I:%M %p"),
        }
    finally:
        conn.close()
