"""Database models for Face Recognition System"""
import os
import sys
from datetime import datetime

# Add backend dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import BASE_DIR

db_path = os.path.join(BASE_DIR, 'data', 'face_recognition.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)

# Use Flask-SQLAlchemy ORM-style with raw sqlite3 for simplicity
import sqlite3


def get_db():
    """Get database connection"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Initialize database tables"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            student_id TEXT UNIQUE NOT NULL,
            id_card TEXT NOT NULL,
            face_image_path TEXT,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS recognition_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            confidence REAL,
            image_path TEXT,
            recognized_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS attendance_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            check_in TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'present',
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_records_user_id ON recognition_records(user_id);
        CREATE INDEX IF NOT EXISTS idx_records_time ON recognition_records(recognized_at);
        CREATE INDEX IF NOT EXISTS idx_users_student_id ON users(student_id);
    ''')

    # Create default admin if not exists
    cursor.execute("SELECT id FROM users WHERE username = ?", ('admin',))
    if cursor.fetchone() is None:
        from werkzeug.security import generate_password_hash
        cursor.execute(
            "INSERT INTO users (username, password_hash, student_id, id_card, role) VALUES (?, ?, ?, ?, ?)",
            ('admin', generate_password_hash('admin123'), 'ADMIN001', 'admin_id_card', 'admin')
        )

    conn.commit()
    conn.close()
    print(f"[DB] Initialized at {db_path}")


# User operations
def create_user(username, password_hash, student_id, id_card, face_image_path=None):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash, student_id, id_card, face_image_path) VALUES (?, ?, ?, ?, ?)",
            (username, password_hash, student_id, id_card, face_image_path)
        )
        conn.commit()
        user_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        return user_id
    except sqlite3.IntegrityError as e:
        raise ValueError(f"用户名或学号已存在: {e}")
    finally:
        conn.close()


def get_user_by_id(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None


def get_user_by_username(username):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


def get_all_users():
    conn = get_db()
    users = conn.execute(
        "SELECT id, username, student_id, role, created_at, is_active FROM users ORDER BY id"
    ).fetchall()
    conn.close()
    return [dict(u) for u in users]


def update_user(user_id, **kwargs):
    conn = get_db()
    fields = []
    values = []
    for key, val in kwargs.items():
        fields.append(f"{key} = ?")
        values.append(val)
    values.append(user_id)
    conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()


def delete_user(user_id):
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


# Recognition records
def add_recognition_record(user_id, confidence=None, image_path=None):
    conn = get_db()
    conn.execute(
        "INSERT INTO recognition_records (user_id, confidence, image_path) VALUES (?, ?, ?)",
        (user_id, confidence, image_path)
    )
    conn.commit()
    conn.close()


def get_recognition_records(user_id=None, start_date=None, end_date=None, limit=100, offset=0):
    conn = get_db()
    query = """
        SELECT r.*, u.username, u.student_id
        FROM recognition_records r
        JOIN users u ON r.user_id = u.id
        WHERE 1=1
    """
    params = []
    if user_id:
        query += " AND r.user_id = ?"
        params.append(user_id)
    if start_date:
        query += " AND r.recognized_at >= ?"
        params.append(start_date)
    if end_date:
        query += " AND r.recognized_at <= ?"
        params.append(end_date)
    query += " ORDER BY r.recognized_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    records = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in records]


def get_recognition_count(user_id=None, start_date=None, end_date=None):
    conn = get_db()
    query = "SELECT COUNT(*) as count FROM recognition_records WHERE 1=1"
    params = []
    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)
    if start_date:
        query += " AND recognized_at >= ?"
        params.append(start_date)
    if end_date:
        query += " AND recognized_at <= ?"
        params.append(end_date)
    result = conn.execute(query, params).fetchone()
    conn.close()
    return result['count'] if result else 0


def get_recognition_stats(user_id=None):
    """Get recognition statistics by day, week, month"""
    conn = get_db()
    base_query = "FROM recognition_records WHERE 1=1"
    params = []
    if user_id:
        base_query += " AND user_id = ?"
        params.append(user_id)

    today = "date('now', 'localtime')"
    week_ago = "date('now', 'localtime', '-7 days')"
    month_ago = "date('now', 'localtime', '-30 days')"

    today_count = conn.execute(
        f"SELECT COUNT(*) as count {base_query} AND date(recognized_at) = {today}", params
    ).fetchone()['count']

    week_count = conn.execute(
        f"SELECT COUNT(*) as count {base_query} AND date(recognized_at) >= {week_ago}", params
    ).fetchone()['count']

    month_count = conn.execute(
        f"SELECT COUNT(*) as count {base_query} AND date(recognized_at) >= {month_ago}", params
    ).fetchone()['count']

    total = conn.execute(
        f"SELECT COUNT(*) as count {base_query}", params
    ).fetchone()['count']

    conn.close()
    return {
        'today': today_count,
        'week': week_count,
        'month': month_count,
        'total': total
    }


def get_daily_stats(user_id=None, days=30):
    """Get daily recognition counts for chart"""
    conn = get_db()
    query = """
        SELECT date(recognized_at) as day, COUNT(*) as count
        FROM recognition_records
        WHERE recognized_at >= datetime('now', 'localtime', ?)
    """
    params = [f'-{days} days']
    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)
    query += " GROUP BY day ORDER BY day"
    records = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in records]


def get_user_recognition_summary():
    """Get summary per user for admin"""
    conn = get_db()
    query = """
        SELECT u.id, u.username, u.student_id,
               COUNT(r.id) as total_recognitions,
               MAX(r.recognized_at) as last_recognition,
               SUM(CASE WHEN date(r.recognized_at) = date('now', 'localtime') THEN 1 ELSE 0 END) as today_count,
               SUM(CASE WHEN r.recognized_at >= datetime('now', 'localtime', '-7 days') THEN 1 ELSE 0 END) as week_count,
               SUM(CASE WHEN r.recognized_at >= datetime('now', 'localtime', '-30 days') THEN 1 ELSE 0 END) as month_count
        FROM users u
        LEFT JOIN recognition_records r ON u.id = r.user_id
        WHERE u.role = 'user'
        GROUP BY u.id
        ORDER BY total_recognitions DESC
    """
    records = conn.execute(query).fetchall()
    conn.close()
    return [dict(r) for r in records]


if __name__ == '__main__':
    init_db()
    print("Database initialized successfully!")
