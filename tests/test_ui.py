import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QMessageBox
from main import TaskTracker
from task_store import Task, TaskStore


class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(Path(self.temp.name) / "tasks.db")
        self.group = self.store.add_group("Work")
        self.window = TaskTracker(self.store)

    def tearDown(self):
        self.window.close()
        self.temp.cleanup()

    def test_add_and_filter(self):
        self.window.title_input.setText("Write")
        self.window.save_task()
        self.assertEqual(self.window.table.rowCount(), 1)
        self.assertEqual(self.window.metrics["count"].text(), "1")
        self.window.search.setText("other")
        self.assertEqual(self.window.table.rowCount(), 0)
        self.assertEqual(self.window.metrics["count"].text(), "0")

    def test_sorted_edit_and_confirmed_delete(self):
        for title in ("Zebra", "Apple"):
            self.store.save_task(Task(self.group, 1, title, "2026-01-02T10:00:00", 30, 8, 7, "", 0))
        self.window.load_tasks()
        self.window.table.sortItems(2, Qt.AscendingOrder)
        self.window.table.selectRow(0)
        self.window.edit_selected()
        self.assertEqual(self.window.title_input.text(), "Apple")
        self.window.title_input.setText("Apricot")
        self.window.save_task()
        self.window.table.sortItems(2, Qt.AscendingOrder)
        self.window.table.selectRow(0)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            self.window.delete_selected()
        self.assertEqual(len(self.store.tasks()), 2)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            self.window.delete_selected()
        self.assertEqual([row["title"] for row in self.store.tasks()], ["Zebra"])
