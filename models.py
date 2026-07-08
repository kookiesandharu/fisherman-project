import sqlite3
from datetime import datetime
from typing import Any, Optional

from werkzeug.security import check_password_hash, generate_password_hash

from config import DB_PATH


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row["name"] == column for row in rows)


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'Fisherman',
                profile_photo TEXT,
                boat_name TEXT,
                harbor TEXT,
                emergency_contact_name TEXT,
                emergency_contact_phone TEXT,
                fishing_experience TEXT,
                location_preference TEXT,
                dark_mode INTEGER DEFAULT 1,
                accessibility_mode TEXT DEFAULT 'standard',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS emergency_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_name TEXT NOT NULL,
                time TEXT NOT NULL,
                location TEXT NOT NULL,
                reason TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                rescue_center TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                notes TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS weather_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                location TEXT NOT NULL,
                temperature REAL NOT NULL,
                weather TEXT NOT NULL,
                wind REAL NOT NULL,
                alert_level TEXT,
                recommendation TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            """
        )
        if not _column_exists(conn, "users", "profile_photo"):
            conn.execute("ALTER TABLE users ADD COLUMN profile_photo TEXT")
        if not _column_exists(conn, "users", "boat_name"):
            conn.execute("ALTER TABLE users ADD COLUMN boat_name TEXT")
        if not _column_exists(conn, "users", "harbor"):
            conn.execute("ALTER TABLE users ADD COLUMN harbor TEXT")
        if not _column_exists(conn, "users", "emergency_contact_name"):
            conn.execute("ALTER TABLE users ADD COLUMN emergency_contact_name TEXT")
        if not _column_exists(conn, "users", "emergency_contact_phone"):
            conn.execute("ALTER TABLE users ADD COLUMN emergency_contact_phone TEXT")
        if not _column_exists(conn, "users", "fishing_experience"):
            conn.execute("ALTER TABLE users ADD COLUMN fishing_experience TEXT")
        if not _column_exists(conn, "users", "location_preference"):
            conn.execute("ALTER TABLE users ADD COLUMN location_preference TEXT")
        if not _column_exists(conn, "users", "dark_mode"):
            conn.execute("ALTER TABLE users ADD COLUMN dark_mode INTEGER DEFAULT 1")
        if not _column_exists(conn, "users", "accessibility_mode"):
            conn.execute("ALTER TABLE users ADD COLUMN accessibility_mode TEXT DEFAULT 'standard'")
        if not _column_exists(conn, "emergency_alerts", "latitude"):
            conn.execute("ALTER TABLE emergency_alerts ADD COLUMN latitude REAL")
        if not _column_exists(conn, "emergency_alerts", "longitude"):
            conn.execute("ALTER TABLE emergency_alerts ADD COLUMN longitude REAL")
        if not _column_exists(conn, "emergency_alerts", "rescue_center"):
            conn.execute("ALTER TABLE emergency_alerts ADD COLUMN rescue_center TEXT")
        if not _column_exists(conn, "emergency_alerts", "status"):
            conn.execute("ALTER TABLE emergency_alerts ADD COLUMN status TEXT NOT NULL DEFAULT 'open'")
        if not _column_exists(conn, "emergency_alerts", "notes"):
            conn.execute("ALTER TABLE emergency_alerts ADD COLUMN notes TEXT")
        if not _column_exists(conn, "emergency_alerts", "updated_at"):
            conn.execute("ALTER TABLE emergency_alerts ADD COLUMN updated_at TEXT")
        if not _column_exists(conn, "weather_history", "alert_level"):
            conn.execute("ALTER TABLE weather_history ADD COLUMN alert_level TEXT")
        if not _column_exists(conn, "weather_history", "recommendation"):
            conn.execute("ALTER TABLE weather_history ADD COLUMN recommendation TEXT")
        conn.commit()
    finally:
        conn.close()


def seed_admin() -> None:
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", ("admin",)).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO users (username, email, password_hash, role, harbor, emergency_contact_name, emergency_contact_phone, fishing_experience, location_preference) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "admin",
                    "admin@seaguard.com",
                    generate_password_hash("admin123"),
                    "Administrator",
                    "Chennai Port",
                    "Coast Guard HQ",
                    "+91-9876543210",
                    "12 years",
                    "Indian Ocean",
                ),
            )
            conn.commit()
    finally:
        conn.close()


def create_user(username: str, email: str, password: str, role: str = "Fisherman") -> Optional[dict[str, Any]]:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, email, generate_password_hash(password), role),
        )
        conn.commit()
        user_id = conn.execute("SELECT last_insert_rowid() AS user_id").fetchone()["user_id"]
        return get_user_by_id(user_id)
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def update_user_profile(user_id: int, payload: dict[str, Any]) -> Optional[sqlite3.Row]:
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE users SET
                profile_photo = ?,
                boat_name = ?,
                harbor = ?,
                emergency_contact_name = ?,
                emergency_contact_phone = ?,
                fishing_experience = ?,
                location_preference = ?,
                dark_mode = ?,
                accessibility_mode = ?
            WHERE id = ?
            """,
            (
                payload.get("profile_photo"),
                payload.get("boat_name"),
                payload.get("harbor"),
                payload.get("emergency_contact_name"),
                payload.get("emergency_contact_phone"),
                payload.get("fishing_experience"),
                payload.get("location_preference"),
                int(payload.get("dark_mode", 1)),
                payload.get("accessibility_mode", "standard"),
                user_id,
            ),
        )
        conn.commit()
        return get_user_by_id(user_id)
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> Optional[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()


def get_user_by_username(username: str) -> Optional[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    finally:
        conn.close()


def get_user_by_email(email: str) -> Optional[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    finally:
        conn.close()


def authenticate_user(username: str, password: str) -> Optional[sqlite3.Row]:
    user = get_user_by_username(username) or get_user_by_email(username)
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


def get_all_users() -> list[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    finally:
        conn.close()


def delete_user(user_id: int) -> bool:
    conn = get_connection()
    try:
        cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def create_emergency_alert(
    user_id: Optional[int],
    user_name: str,
    time_value: str,
    location: str,
    reason: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    rescue_center: Optional[str] = None,
    status: str = "open",
    notes: Optional[str] = None,
) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO emergency_alerts (
                user_id, user_name, time, location, reason, latitude, longitude, rescue_center, status, notes, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                user_name,
                time_value,
                location,
                reason,
                latitude,
                longitude,
                rescue_center,
                status,
                notes,
                datetime.utcnow().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def update_emergency_status(alert_id: int, status: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE emergency_alerts SET status = ?, updated_at = ? WHERE id = ?",
            (status, datetime.utcnow().isoformat(), alert_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_emergency_alerts() -> list[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM emergency_alerts ORDER BY created_at DESC").fetchall()
    finally:
        conn.close()


def log_weather_search(
    user_id: int,
    location: str,
    temperature: float,
    weather: str,
    wind: float,
    alert_level: Optional[str] = None,
    recommendation: Optional[str] = None,
) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO weather_history (user_id, location, temperature, weather, wind, alert_level, recommendation) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, location, temperature, weather, wind, alert_level, recommendation),
        )
        conn.commit()
    finally:
        conn.close()


def get_weather_history(user_id: Optional[int] = None) -> list[sqlite3.Row]:
    conn = get_connection()
    try:
        if user_id is None:
            return conn.execute("SELECT * FROM weather_history ORDER BY created_at DESC").fetchall()
        return conn.execute(
            "SELECT * FROM weather_history WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


def log_audit_event(user_id: Optional[int], action: str, details: Optional[str] = None) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO audit_logs (user_id, action, details) VALUES (?, ?, ?)",
            (user_id, action, details),
        )
        conn.commit()
    finally:
        conn.close()


def get_audit_logs(limit: int = 50) -> list[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    finally:
        conn.close()


def get_stats() -> dict[str, int]:
    conn = get_connection()
    try:
        users = conn.execute("SELECT COUNT(*) AS count FROM users").fetchone()["count"]
        alerts = conn.execute("SELECT COUNT(*) AS count FROM emergency_alerts").fetchone()["count"]
        history = conn.execute("SELECT COUNT(*) AS count FROM weather_history").fetchone()["count"]
        open_alerts = conn.execute("SELECT COUNT(*) AS count FROM emergency_alerts WHERE status = 'open'").fetchone()["count"]
        return {"users": users, "alerts": alerts, "history": history, "open_alerts": open_alerts}
    finally:
        conn.close()
