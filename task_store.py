"""SQLite persistence for the daily task tracker."""
import csv
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

HEADERS = ("Group", "Task #", "Title", "Time", "Duration", "Focus", "Grade", "Reason", "Workout")
SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER REFERENCES groups(id), task_number INTEGER, title TEXT,
    date_time TEXT, duration_minutes INTEGER, focus_rate INTEGER,
    output_grade INTEGER, grade_reason TEXT, workout_minutes INTEGER
);
CREATE INDEX IF NOT EXISTS idx_tasks_group_date ON tasks(group_id, date_time);
"""


@dataclass(frozen=True)
class Task:
    group_id: int
    task_number: int
    title: str
    date_time: str
    duration_minutes: int
    focus_rate: int
    output_grade: int
    grade_reason: str
    workout_minutes: int

    def values(self):
        title = self.title.strip()
        if not title or len(title) > 250:
            raise ValueError("Enter a title of 1–250 characters.")
        if self.group_id is None:
            raise ValueError("Select or create a group.")
        timestamp = datetime.fromisoformat(self.date_time)
        if timestamp.tzinfo is not None:
            raise ValueError("Use a local date and time without timezone.")
        if not 0 <= self.task_number <= 9999:
            raise ValueError("Task number must be 0–9999.")
        if not 1 <= self.duration_minutes <= 1440:
            raise ValueError("Duration must be 1–1440 minutes.")
        if not 0 <= self.workout_minutes <= 1440:
            raise ValueError("Workout must be 0–1440 minutes.")
        if not 1 <= self.focus_rate <= 10 or not 1 <= self.output_grade <= 10:
            raise ValueError("Focus and grade must be 1–10.")
        return (self.group_id, self.task_number, title, timestamp.isoformat(timespec="seconds"),
                self.duration_minutes, self.focus_rate, self.output_grade,
                self.grade_reason.strip(), self.workout_minutes)


def prepare_database(destination, legacy=None):
    """Seed a new local database with a consistent copy of the bundled database."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or legacy is None or not Path(legacy).is_file():
        return destination
    source = sqlite3.connect(Path(legacy).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        # Exclusive creation; never replace an existing user's database.
        with destination.open("xb"):
            pass
        try:
            target = sqlite3.connect(destination)
            try:
                source.backup(target)
            finally:
                target.close()
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    finally:
        source.close()
    return destination


class TaskStore:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        try:
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA busy_timeout=5000")
            self.conn.executescript(SCHEMA)
        except Exception:
            self.conn.close()
            raise

    def close(self):
        self.conn.close()

    def groups(self):
        return self.conn.execute("SELECT id, name FROM groups ORDER BY name COLLATE NOCASE").fetchall()

    def add_group(self, name):
        name = name.strip()
        if not name or len(name) > 100:
            raise ValueError("Group name must contain 1–100 characters.")
        with self.conn:
            if self.conn.execute("SELECT 1 FROM groups WHERE name = ? COLLATE NOCASE", (name,)).fetchone():
                raise ValueError("A group with this name already exists.")
            return self.conn.execute("INSERT INTO groups(name) VALUES (?)", (name,)).lastrowid

    def save_task(self, task, task_id=None):
        values = task.values()
        with self.conn:
            if task_id is None:
                return self.conn.execute("""
                    INSERT INTO tasks(group_id, task_number, title, date_time, duration_minutes,
                                      focus_rate, output_grade, grade_reason, workout_minutes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, values).lastrowid
            cursor = self.conn.execute("""
                UPDATE tasks SET group_id=?, task_number=?, title=?, date_time=?, duration_minutes=?,
                                 focus_rate=?, output_grade=?, grade_reason=?, workout_minutes=?
                WHERE id=?
            """, values + (task_id,))
            if cursor.rowcount != 1:
                raise ValueError("Task no longer exists.")
            return task_id

    def get_task(self, task_id):
        row = self.conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError("Task no longer exists.")
        return row

    def delete_task(self, task_id):
        with self.conn:
            cursor = self.conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
            if cursor.rowcount != 1:
                raise ValueError("Task no longer exists.")

    def tasks(self, group_id=None, search="", start=None, end=None):
        conditions, params = [], []
        if group_id is not None:
            conditions.append("t.group_id=?")
            params.append(group_id)
        if search.strip():
            conditions.append("(instr(lower(coalesce(t.title,'')), lower(?)) > 0 OR instr(lower(coalesce(t.grade_reason,'')), lower(?)) > 0)")
            params.extend([search.strip()] * 2)
        if start:
            conditions.append("date(t.date_time)>=?")
            params.append(start)
        if end:
            conditions.append("date(t.date_time)<=?")
            params.append(end)
        sql = """SELECT t.*, coalesce(g.name, '(No group)') AS group_name
                 FROM tasks t LEFT JOIN groups g ON t.group_id=g.id"""
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        return self.conn.execute(sql + " ORDER BY t.date_time DESC, t.id DESC", params).fetchall()

    def export(self, path, rows):
        path = Path(path).resolve()
        protected = [self.path] + [Path(str(self.path) + suffix) for suffix in ("-wal", "-shm", "-journal")]
        if any(path == p or (path.exists() and p.exists() and path.samefile(p)) for p in protected):
            raise ValueError("Cannot overwrite the open database or its journal.")
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(HEADERS)
            for row in rows:
                writer.writerow([spreadsheet_safe(value) for value in display_values(row)])


def display_values(row):
    return tuple(row[key] for key in ("group_name", "task_number", "title", "date_time",
                                      "duration_minutes", "focus_rate", "output_grade", "grade_reason", "workout_minutes"))


def spreadsheet_safe(value):
    # Prevent text from being interpreted as a spreadsheet formula.
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def summarize(rows):
    def total(key):
        return sum(row[key] or 0 for row in rows)
    def average(key):
        values = [row[key] for row in rows if isinstance(row[key], (int, float))]
        return sum(values) / len(values) if values else None
    return {"count": len(rows), "duration": total("duration_minutes"), "workout": total("workout_minutes"),
            "focus": average("focus_rate"), "grade": average("output_grade")}
