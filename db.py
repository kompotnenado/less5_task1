"""Работа с базой данных SQLite3 для приложения-напоминалки."""

import os
import sqlite3
from datetime import datetime

DB_PATH = os.environ.get(
    "REMINDER_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "reminders.db"),
)

DT_FORMAT = "%Y-%m-%d %H:%M:%S"

STATUS_PENDING = "Ожидает"
STATUS_DONE = "Готово"
STATUS_OVERDUE = "Просрочено"
STATUS_CANCELLED = "Отменено"
STATUSES = (STATUS_PENDING, STATUS_DONE, STATUS_OVERDUE, STATUS_CANCELLED)


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Проверяет наличие таблиц и создаёт их, если их нет."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reminders (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                remind_at   TEXT NOT NULL,
                status      TEXT NOT NULL DEFAULT 'Ожидает'
                            CHECK (status IN ('Ожидает', 'Готово', 'Просрочено', 'Отменено')),
                created_at  TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_reminders_status_time "
            "ON reminders (status, remind_at)"
        )


def add_reminder(title, description, remind_at):
    """Добавляет напоминание. remind_at — объект datetime. Возвращает id."""
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO reminders (title, description, remind_at, status, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                title,
                description,
                remind_at.strftime(DT_FORMAT),
                STATUS_PENDING,
                datetime.now().strftime(DT_FORMAT),
            ),
        )
        return cur.lastrowid


def delete_reminder(reminder_id):
    with _connect() as conn:
        conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))


def set_status(reminder_id, status):
    if status not in STATUSES:
        raise ValueError(f"Неизвестный статус: {status}")
    with _connect() as conn:
        conn.execute("UPDATE reminders SET status = ? WHERE id = ?", (status, reminder_id))


def snooze(reminder_id, new_time):
    """Переносит напоминание на новое время и возвращает его в статус «Ожидает»."""
    with _connect() as conn:
        conn.execute(
            "UPDATE reminders SET remind_at = ?, status = ? WHERE id = ?",
            (new_time.strftime(DT_FORMAT), STATUS_PENDING, reminder_id),
        )


def get_reminders(status=None):
    """Список напоминаний; status=None — все."""
    with _connect() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE status = ? ORDER BY remind_at", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM reminders ORDER BY remind_at").fetchall()
    return [dict(r) for r in rows]


def get_due_reminders(now=None):
    """Напоминания в статусе «Ожидает», время которых уже наступило."""
    now = now or datetime.now()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM reminders WHERE status = ? AND remind_at <= ? ORDER BY remind_at",
            (STATUS_PENDING, now.strftime(DT_FORMAT)),
        ).fetchall()
    return [dict(r) for r in rows]


def get_stats():
    with _connect() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM reminders GROUP BY status"
        ).fetchall()
    stats = {s: 0 for s in STATUSES}
    for r in rows:
        stats[r["status"]] = r["cnt"]
    stats["Всего"] = sum(stats[s] for s in STATUSES)
    return stats
