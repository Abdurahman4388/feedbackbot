import os
from datetime import datetime

# If DATABASE_URL is set (Railway PostgreSQL), use psycopg2. Otherwise, use SQLite.
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    import psycopg2
    import psycopg2.extras

    def get_connection():
        """Returns a PostgreSQL connection."""
        conn = psycopg2.connect(DATABASE_URL)
        return conn

    def init_db():
        """Initializes the PostgreSQL schema."""
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS feedback (
                    id SERIAL PRIMARY KEY,
                    category TEXT NOT NULL,
                    feedback_type TEXT NOT NULL DEFAULT 'General',
                    side TEXT NOT NULL DEFAULT 'Unknown',
                    text TEXT NOT NULL,
                    sender_id TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()
        finally:
            conn.close()

    def add_feedback(category: str, text: str, feedback_type: str = 'General', side: str = 'Unknown', sender_id=None):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO feedback (category, feedback_type, side, text, sender_id, timestamp) VALUES (%s, %s, %s, %s, %s, %s)",
                (category, feedback_type, side, text, str(sender_id) if sender_id else None, datetime.utcnow())
            )
            conn.commit()
        finally:
            conn.close()

    def get_recent_feedback(limit: int = 10):
        """Retrieves the most recent feedback entries from PostgreSQL."""
        conn = get_connection()
        try:
            cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            cursor.execute(
                "SELECT * FROM feedback ORDER BY timestamp DESC LIMIT %s",
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_feedback_by_category(category: str):
        """Retrieves feedback filtered by category from PostgreSQL."""
        conn = get_connection()
        try:
            cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            cursor.execute(
                "SELECT * FROM feedback WHERE category = %s ORDER BY timestamp DESC",
                (category,)
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_analytics():
        """Returns basic counts of feedback per category from PostgreSQL."""
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT category, COUNT(*) as count FROM feedback GROUP BY category"
            )
            return {row[0]: row[1] for row in cursor.fetchall()}
        finally:
            conn.close()

else:
    # ── Local development: use SQLite ──────────────────────────────────────────
    import sqlite3

    DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "feedback.db")

    def get_connection():
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db():
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    feedback_type TEXT NOT NULL DEFAULT 'General',
                    side TEXT NOT NULL DEFAULT 'Unknown',
                    text TEXT NOT NULL,
                    sender_id TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()
        finally:
            conn.close()

    def add_feedback(category: str, text: str, feedback_type: str = 'General', side: str = 'Unknown', sender_id=None):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO feedback (category, feedback_type, side, text, sender_id, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (category, feedback_type, side, text, str(sender_id) if sender_id else None, datetime.utcnow())
            )
            conn.commit()
        finally:
            conn.close()

    def get_recent_feedback(limit: int = 10):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM feedback ORDER BY timestamp DESC LIMIT ?",
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_feedback_by_category(category: str):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM feedback WHERE category = ? ORDER BY timestamp DESC",
                (category,)
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_analytics():
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT category, COUNT(*) as count FROM feedback GROUP BY category"
            )
            return {row['category']: row['count'] for row in cursor.fetchall()}
        finally:
            conn.close()
