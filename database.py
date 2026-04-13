import sqlite3
import os
from datetime import datetime

# Path to the SQLite database file
# Using an absolute path or a path relative to the script location
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "feedback.db")

def get_connection():
    """Returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Access columns by name
    return conn

def init_db():
    """Initializes the database schema."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
    finally:
        conn.close()

def add_feedback(category: str, text: str):
    """Inserts an anonymous feedback record."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO feedback (category, text, timestamp) VALUES (?, ?, ?)",
            (category, text, datetime.utcnow())
        )
        conn.commit()
    finally:
        conn.close()

def get_recent_feedback(limit: int = 10):
    """Retrieves the most recent feedback entries."""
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
    """Retrieves feedback filtered by category."""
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
    """Returns basic counts of feedback per category."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT category, COUNT(*) as count FROM feedback GROUP BY category"
        )
        return {row['category']: row['count'] for row in cursor.fetchall()}
    finally:
        conn.close()
