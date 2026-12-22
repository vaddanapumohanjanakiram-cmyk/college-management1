"""
CampusConnect AI - Configuration Settings
All paths and hackathon-demo assumptions live here for easy maintenance.
"""

import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "campusconnect.db")
SECRET_FILE = os.path.join(DATA_DIR, ".secret_key")


def _load_or_create_secret_key() -> str:
    """Use SECRET_KEY env var if set; otherwise persist a local random key."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE, "r", encoding="utf-8") as f:
            key = f.read().strip()
            if key:
                return key
    key = secrets.token_hex(32)
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(key)
    return key


class Config:
    APP_NAME = "CampusConnect AI"
    APP_TAGLINE = "Smart College Management & Student Support System"
    COLLEGE_NAME = "Aurora Institute of Technology & Data Science (Demo Campus)"
    SECRET_KEY = _load_or_create_secret_key()
    DATABASE_PATH = DB_PATH

    # Security settings for session cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 4  # 4 hours

    # Hackathon analytics assumption (explicitly shown in Admin Dashboard)
    MINUTES_SAVED_PER_ANSWERED_CHAT = 4.5
    STAFF_HOURS_PER_DAY = 7.0

    # Demo banner text
    DEMO_DATA_NOTICE = (
        "Demo Environment: All student records, fees, schedules, and announcements "
        "shown here are sample data created for hackathon demonstration."
    )
