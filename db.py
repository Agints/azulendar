"""SQLite persistence layer for Azulendar Lite (Apache 2.0)."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "azulendar_lite.db"

VALID_WATCHES = ("1st Watch", "2nd Watch", "3rd Watch")
VALID_SHIFT_STATUSES = ("Scheduled", "On Duty", "Covered", "Off")
VALID_TRADE_STATUSES = ("Pending", "Approved", "Denied")

SAMPLE_SHIFTS = [
    ("Elena Morales", "MPD-1042", "Sergeant", "Central Division", "1st Watch", "2026-05-04", "06:00", "14:00", "Beat 110", "On Duty", "Watch commander briefing"),
    ("Marcus Vance", "MPD-1188", "Officer", "Central Division", "1st Watch", "2026-05-04", "06:00", "14:00", "Beat 112", "On Duty", "Downtown foot patrol"),
    ("Hannah Cho", "MPD-1205", "Officer", "Central Division", "1st Watch", "2026-05-04", "06:00", "14:00", "Beat 115", "Scheduled", "Transit corridor unit"),
    ("David Okafor", "MPD-1314", "Corporal", "Harbor Division", "1st Watch", "2026-05-04", "06:00", "14:00", "Beat 204", "On Duty", "Port perimeter check"),
    ("Priya Nair", "MPD-1420", "Officer", "North Division", "2nd Watch", "2026-05-04", "14:00", "22:00", "Beat 310", "Scheduled", "Afternoon patrol"),
    ("Jordan Reyes", "MPD-1491", "Sergeant", "North Division", "2nd Watch", "2026-05-04", "14:00", "22:00", "Beat 312", "Scheduled", "Field supervisor"),
    ("Claire Bennett", "MPD-1533", "Officer", "Harbor Division", "2nd Watch", "2026-05-04", "14:00", "22:00", "Beat 208", "Scheduled", "Waterfront response"),
    ("Samuel Brooks", "MPD-1607", "Officer", "East Division", "2nd Watch", "2026-05-04", "14:00", "22:00", "Beat 402", "Covered", "Covered by Officer Grant"),
    ("Nadia Haddad", "MPD-1719", "Sergeant", "East Division", "3rd Watch", "2026-05-04", "22:00", "06:00", "Beat 405", "Scheduled", "Night watch lead"),
    ("Trevor Walsh", "MPD-1764", "Officer", "Central Division", "3rd Watch", "2026-05-04", "22:00", "06:00", "Beat 118", "Scheduled", "Overnight patrol"),
    ("Keiko Tanaka", "MPD-1822", "Officer", "North Division", "3rd Watch", "2026-05-04", "22:00", "06:00", "Beat 319", "Scheduled", "K9 support unit"),
    ("Andre Sterling", "MPD-1890", "Officer", "Harbor Division", "3rd Watch", "2026-05-04", "22:00", "06:00", "Beat 211", "Off", "Scheduled day off"),
]

SAMPLE_TRADES = [
    (5, "Priya Nair", "Lucas Grant", "Family medical appointment", "Pending", None),
    (10, "Trevor Walsh", "Devon Price", "Training workshop coverage", "Pending", None),
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_db_path() -> str:
    return os.environ.get("AZULENDAR_DB_PATH", str(DEFAULT_DB_PATH))


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    if target != ":memory:":
        Path(target).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                officer_name TEXT NOT NULL,
                badge_number TEXT NOT NULL,
                rank TEXT NOT NULL DEFAULT 'Officer',
                division TEXT NOT NULL,
                watch TEXT NOT NULL,
                shift_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                beat TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Scheduled',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS shift_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shift_id INTEGER NOT NULL,
                requesting_officer TEXT NOT NULL,
                covering_officer TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending',
                reviewed_by TEXT,
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                FOREIGN KEY (shift_id) REFERENCES shifts(id) ON DELETE CASCADE
            );
            """
        )

        shift_count = conn.execute("SELECT COUNT(*) FROM shifts").fetchone()[0]
        if shift_count == 0:
            now = utc_now_iso()
            conn.executemany(
                """
                INSERT INTO shifts (
                    officer_name, badge_number, rank, division, watch,
                    shift_date, start_time, end_time, beat, status, notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [(*row, now) for row in SAMPLE_SHIFTS],
            )
            conn.executemany(
                """
                INSERT INTO shift_trades (
                    shift_id, requesting_officer, covering_officer, reason,
                    status, reviewed_by, created_at, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                [(*row, now) for row in SAMPLE_TRADES],
            )
        conn.commit()
    finally:
        conn.close()


def list_shifts(
    watch: Optional[str] = None,
    division: Optional[str] = None,
    status: Optional[str] = None,
    q: Optional[str] = None,
    db_path: Optional[str] = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if watch:
        clauses.append("watch = ?")
        params.append(watch)
    if division:
        clauses.append("division = ?")
        params.append(division)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if q:
        like = f"%{q.strip()}%"
        clauses.append("(officer_name LIKE ? OR badge_number LIKE ? OR beat LIKE ? OR division LIKE ?)")
        params.extend([like, like, like, like])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM shifts {where} ORDER BY shift_date ASC, watch ASC, id ASC"

    conn = get_connection(db_path)
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_shift(shift_id: int, db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_shift(payload: dict[str, Any], db_path: Optional[str] = None) -> dict[str, Any]:
    now = utc_now_iso()
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO shifts (
                officer_name, badge_number, rank, division, watch,
                shift_date, start_time, end_time, beat, status, notes, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["officer_name"],
                payload["badge_number"],
                payload.get("rank", "Officer"),
                payload["division"],
                payload["watch"],
                payload["shift_date"],
                payload["start_time"],
                payload["end_time"],
                payload.get("beat", ""),
                payload.get("status", "Scheduled"),
                payload.get("notes", ""),
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM shifts WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def update_shift(shift_id: int, updates: dict[str, Any], db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    allowed = {
        "officer_name",
        "badge_number",
        "rank",
        "division",
        "watch",
        "shift_date",
        "start_time",
        "end_time",
        "beat",
        "status",
        "notes",
    }
    fields = {k: v for k, v in updates.items() if k in allowed and v is not None}
    conn = get_connection(db_path)
    try:
        existing = conn.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
        if not existing:
            return None
        if not fields:
            return dict(existing)

        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [shift_id]
        conn.execute(f"UPDATE shifts SET {set_clause} WHERE id = ?", params)
        conn.commit()
        row = conn.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def list_trades(status: Optional[str] = None, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    sql = """
        SELECT
            t.id,
            t.shift_id,
            t.requesting_officer,
            t.covering_officer,
            t.reason,
            t.status,
            t.reviewed_by,
            t.created_at,
            t.reviewed_at,
            s.division,
            s.watch,
            s.shift_date,
            s.start_time,
            s.end_time,
            s.beat
        FROM shift_trades t
        JOIN shifts s ON s.id = t.shift_id
    """
    params: list[Any] = []
    if status:
        sql += " WHERE t.status = ?"
        params.append(status)
    sql += " ORDER BY CASE t.status WHEN 'Pending' THEN 0 ELSE 1 END, t.id DESC"

    conn = get_connection(db_path)
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def create_trade(payload: dict[str, Any], db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    now = utc_now_iso()
    conn = get_connection(db_path)
    try:
        shift = conn.execute("SELECT * FROM shifts WHERE id = ?", (payload["shift_id"],)).fetchone()
        if not shift:
            return None
        cur = conn.execute(
            """
            INSERT INTO shift_trades (
                shift_id, requesting_officer, covering_officer, reason,
                status, reviewed_by, created_at, reviewed_at
            ) VALUES (?, ?, ?, ?, 'Pending', NULL, ?, NULL)
            """,
            (
                payload["shift_id"],
                payload["requesting_officer"],
                payload["covering_officer"],
                payload.get("reason", ""),
                now,
            ),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT
                t.*,
                s.division, s.watch, s.shift_date, s.start_time, s.end_time, s.beat
            FROM shift_trades t
            JOIN shifts s ON s.id = t.shift_id
            WHERE t.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def review_trade(
    trade_id: int,
    status: str,
    reviewed_by: str,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    now = utc_now_iso()
    conn = get_connection(db_path)
    try:
        trade = conn.execute("SELECT * FROM shift_trades WHERE id = ?", (trade_id,)).fetchone()
        if not trade:
            return None
        conn.execute(
            """
            UPDATE shift_trades
            SET status = ?, reviewed_by = ?, reviewed_at = ?
            WHERE id = ?
            """,
            (status, reviewed_by, now, trade_id),
        )
        if status == "Approved":
            note = f"Trade approved ({reviewed_by}): {trade['covering_officer']} covering for {trade['requesting_officer']}"
            conn.execute(
                """
                UPDATE shifts
                SET officer_name = ?, status = 'Covered', notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (trade["covering_officer"], note, now, trade["shift_id"]),
            )
        conn.commit()
        row = conn.execute(
            """
            SELECT
                t.*,
                s.division, s.watch, s.shift_date, s.start_time, s.end_time, s.beat
            FROM shift_trades t
            JOIN shifts s ON s.id = t.shift_id
            WHERE t.id = ?
            """,
            (trade_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()
