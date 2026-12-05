import csv
import hashlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from task_store import Task, TaskStore, prepare_database, summarize


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "tasks.db"
        self.store = TaskStore(self.path)
        self.group = self.store.add_group("Study")
        self.task = Task(self.group, 1, "Read", "2026-01-02T10:00:00", 30, 8, 7, "Useful", 10)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_create_edit_delete(self):
        task_id = self.store.save_task(self.task)
        self.assertEqual(self.store.get_task(task_id)["title"], "Read")
        self.store.save_task(replace(self.task, title="Review"), task_id)
        self.assertEqual(self.store.get_task(task_id)["title"], "Review")
        self.store.delete_task(task_id)
        self.assertEqual(self.store.tasks(), [])
        with self.assertRaises(ValueError):
            self.store.delete_task(task_id)

    def test_group_validation(self):
        for name in ("", " study ", "x" * 101):
            with self.assertRaises(ValueError):
                self.store.add_group(name)

    def test_invalid_tasks(self):
        for changes in ({"title": " "}, {"duration_minutes": 0}, {"focus_rate": 11},
                        {"output_grade": 0}, {"workout_minutes": -1},
                        {"group_id": None}, {"date_time": "invalid"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.store.save_task(replace(self.task, **changes))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.save_task(replace(self.task, group_id=999))
        self.assertEqual(len(self.store.tasks()), 0)

    def test_filters_and_summary(self):
        self.store.save_task(self.task)
        other = self.store.add_group("Work")
        self.store.save_task(replace(self.task, group_id=other, title="Build", duration_minutes=60,
                                     focus_rate=6, output_grade=9, workout_minutes=0,
                                     date_time="2026-01-03T11:00:00"))
        self.assertEqual(len(self.store.tasks(group_id=self.group, search="READ",
                         start="2026-01-02", end="2026-01-02")), 1)
        self.assertEqual(len(self.store.tasks(search="Useful")), 2)
        self.assertEqual(self.store.tasks(search="%"), [])
        self.assertEqual(summarize(self.store.tasks()), {
            "count": 2, "duration": 90, "workout": 10, "focus": 7.0, "grade": 8.0})
        self.assertIsNone(summarize([])["focus"])

    def test_csv_and_database_protection(self):
        self.store.save_task(replace(self.task, title="=1+1"))
        path = Path(self.temp.name) / "export.csv"
        self.store.export(path, self.store.tasks())
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows[1][2], "'=1+1")
        with self.assertRaises(ValueError):
            self.store.export(self.path, self.store.tasks())
        self.assertEqual(len(self.store.tasks()), 1)

    def test_legacy_orphan_visible(self):
        self.store.conn.execute("INSERT INTO tasks(title) VALUES ('Old record')")
        self.store.conn.commit()
        self.assertEqual(self.store.tasks()[0]["group_name"], "(No group)")


class MigrationTests(unittest.TestCase):
    def test_synthetic_legacy_database_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            legacy = Path(directory) / "legacy.db"
            source = TaskStore(legacy)
            try:
                group = source.add_group("Example group")
                source.save_task(Task(group, 1, "Example task", "2026-01-02T10:00:00", 30, 8, 7, "", 0))
            finally:
                source.close()
            before = hashlib.sha256(legacy.read_bytes()).digest()
            copy = Path(directory) / "local.db"
            prepare_database(copy, legacy)
            store = TaskStore(copy)
            try:
                self.assertEqual(len(store.tasks()), 1)
                self.assertEqual(store.tasks()[0]["title"], "Example task")
                store.add_group("Copy only")
                prepare_database(copy, legacy)
                self.assertIn("Copy only", [row["name"] for row in store.groups()])
            finally:
                store.close()
            self.assertEqual(hashlib.sha256(legacy.read_bytes()).digest(), before)
