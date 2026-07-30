import sqlite3
import os
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "smart_city.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(reset=False):
    if reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'citizen',   -- citizen, officer, admin
        department TEXT,                        -- only for officers
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS departments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL
    );

    CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        description TEXT,
        image_path TEXT,
        category TEXT,
        confidence REAL,
        priority TEXT,
        department TEXT,
        lat REAL,
        lng REAL,
        status TEXT DEFAULT 'Pending',           -- Pending, In Progress, Resolved
        duplicate_of INTEGER,
        officer_id INTEGER,
        completion_image_path TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (officer_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        complaint_id INTEGER,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        rating INTEGER,
        comment TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    departments = [
        "Roads Department",
        "Sanitation Department",
        "Water Works Department",
        "Electrical Department",
        "Parks & Horticulture Department",
        "Drainage & Sewage Department",
        "General Administration",
    ]
    for d in departments:
        cur.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (d,))

    # Seed a default admin and one officer per department (password: "password123")
    cur.execute("SELECT COUNT(*) as c FROM users")
    if cur.fetchone()["c"] == 0:
        pw = generate_password_hash("password123")
        cur.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
            ("City Admin", "admin@smartcity.gov", pw, "admin"),
        )
        officer_seed = [
            ("Roads Officer", "roads@smartcity.gov", "Roads Department"),
            ("Sanitation Officer", "sanitation@smartcity.gov", "Sanitation Department"),
            ("Water Officer", "water@smartcity.gov", "Water Works Department"),
            ("Electrical Officer", "electrical@smartcity.gov", "Electrical Department"),
        ]
        for name, email, dept in officer_seed:
            cur.execute(
                "INSERT INTO users (name, email, password_hash, role, department) VALUES (?,?,?,?,?)",
                (name, email, pw, "officer", dept),
            )
        # Demo citizen
        cur.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
            ("Demo Citizen", "citizen@smartcity.gov", pw, "citizen"),
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db(reset=True)
    print(f"Database initialized at {DB_PATH}")
