"""Daily Task Tracker — desktop interface."""
import argparse
import sqlite3
import sys
from pathlib import Path

from PyQt5.QtCore import QDate, QDateTime, QStandardPaths, Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateEdit, QDateTimeEdit,
    QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from task_store import HEADERS, Task, TaskStore, display_values, summarize


def label(text):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    return item


class TaskTracker(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.edit_id = None
        self.visible_rows = []
        self.setWindowTitle("Daily Task Tracker")
        self.resize(1180, 800)
        self.setMinimumSize(820, 650)
        self.setup_ui()
        self.load_groups()
        self.load_tasks()

    def setup_ui(self):
        self.setStyleSheet("""
            QWidget { background: #18212b; color: #e8eef5; font-size: 13px; }
            QLineEdit, QTextEdit, QComboBox, QSpinBox, QDateEdit, QDateTimeEdit, QTableWidget {
                background: #243342; border: 1px solid #53677d; border-radius: 5px; padding: 5px;
                selection-background-color: #37658b; }
            QPushButton { background: #30465b; border: 1px solid #607c95; border-radius: 6px; padding: 8px; }
            QPushButton:hover { background: #405d76; }
            QPushButton:disabled { color: #a0a9b5; background: #252e38; }
            QPushButton#primary { background: #24674f; border-color: #4a9b7a; }
            QHeaderView::section { background: #30465b; color: #e8eef5; padding: 6px; border: 0; }
            QFrame#card { background: #243342; border: 1px solid #43566a; border-radius: 8px; }
            QFrame#card QLabel { background: transparent; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        title = label("Daily Task Tracker")
        font = title.font()
        font.setPointSize(22)
        font.setBold(True)
        title.setFont(font)
        root.addWidget(title)
        root.addWidget(label("Log completed tasks, review focus and output, and track your time."))

        stats = QHBoxLayout()
        self.metrics = {}
        for key, name in (("count", "Tasks"), ("duration", "Work minutes"), ("focus", "Avg. focus / 10"),
                          ("grade", "Avg. grade / 10"), ("workout", "Workout minutes")):
            card = QFrame()
            card.setObjectName("card")
            layout = QVBoxLayout(card)
            layout.addWidget(label(name))
            value = label("—")
            font = value.font()
            font.setPointSize(19)
            font.setBold(True)
            value.setFont(font)
            layout.addWidget(value)
            self.metrics[key] = value
            stats.addWidget(card, 1)
        root.addLayout(stats)

        self.mode_label = label("New task")
        root.addWidget(self.mode_label)
        form = QGridLayout()
        self.group = QComboBox()
        self.group.setAccessibleName("Task group")
        self.add_group_button = QPushButton("Add group")
        self.add_group_button.clicked.connect(self.add_group)
        group_row = QHBoxLayout()
        group_row.addWidget(self.group, 1)
        group_row.addWidget(self.add_group_button)
        self.number = QSpinBox()
        self.number.setRange(0, 9999)
        self.title_input = QLineEdit()
        self.title_input.setMaxLength(250)
        self.completed = QDateTimeEdit(QDateTime.currentDateTime())
        self.completed.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.completed.setCalendarPopup(True)
        self.duration = QSpinBox()
        self.duration.setRange(1, 1440)
        self.duration.setValue(30)
        self.duration.setSuffix(" min")
        self.focus = QSpinBox()
        self.grade = QSpinBox()
        for widget in (self.focus, self.grade):
            widget.setRange(1, 10)
            widget.setValue(5)
        self.workout = QSpinBox()
        self.workout.setRange(0, 1440)
        self.workout.setSuffix(" min")
        fields = [("Group", group_row), ("Task #", self.number), ("Title", self.title_input),
                  ("Completed", self.completed), ("Duration", self.duration), ("Focus / 10", self.focus),
                  ("Grade / 10", self.grade), ("Workout", self.workout)]
        for index, (name, widget) in enumerate(fields):
            row, col = divmod(index, 4)
            form.addWidget(label(name), row * 2, col)
            if isinstance(widget, QHBoxLayout):
                form.addLayout(widget, row * 2 + 1, col)
            else:
                widget.setAccessibleName(name)
                form.addWidget(widget, row * 2 + 1, col)
        root.addLayout(form)
        self.reason = QTextEdit()
        self.reason.setPlaceholderText("Reason for the grade (optional)")
        self.reason.setAccessibleName("Grade reason")
        self.reason.setMaximumHeight(76)
        root.addWidget(self.reason)
        actions = QHBoxLayout()
        self.save_button = QPushButton("Add task")
        self.save_button.setObjectName("primary")
        self.save_button.clicked.connect(self.save_task)
        self.cancel_button = QPushButton("Cancel edit")
        self.cancel_button.clicked.connect(self.reset_form)
        self.cancel_button.setEnabled(False)
        actions.addWidget(self.save_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        root.addLayout(actions)

        filters = QHBoxLayout()
        self.filter_group = QComboBox()
        self.filter_group.setAccessibleName("Filter by group")
        self.search = QLineEdit()
        self.search.setAccessibleName("Filter by title or reason")
        self.search.setPlaceholderText("Search title or reason")
        self.date_filter = QCheckBox("Date range")
        self.start = QDateEdit(QDate.currentDate().addDays(-30))
        self.end = QDateEdit(QDate.currentDate())
        for widget in (self.start, self.end):
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("yyyy-MM-dd")
            widget.setEnabled(False)
        self.start.setAccessibleName("Start date")
        self.end.setAccessibleName("End date")
        for widget in (self.filter_group, self.search, self.date_filter, self.start, self.end):
            filters.addWidget(widget)
        self.filter_group.currentIndexChanged.connect(self.load_tasks)
        self.search.textChanged.connect(self.load_tasks)
        self.date_filter.toggled.connect(self.toggle_dates)
        self.start.dateChanged.connect(self.load_tasks)
        self.end.dateChanged.connect(self.load_tasks)
        root.addLayout(filters)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(2, 200)
        self.table.setColumnWidth(3, 155)
        self.table.doubleClicked.connect(self.edit_selected)
        root.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        self.edit_button = QPushButton("Edit selected")
        self.delete_button = QPushButton("Delete selected")
        self.edit_button.clicked.connect(self.edit_selected)
        self.delete_button.clicked.connect(self.delete_selected)
        export = QPushButton("Export filtered CSV")
        export.clicked.connect(self.export_csv)
        for widget in (self.edit_button, self.delete_button, export):
            bottom.addWidget(widget)
        bottom.addStretch()
        root.addLayout(bottom)
        self.status = label("Ready")
        root.addWidget(self.status)
        self.table.itemSelectionChanged.connect(self.update_selection)
        self.update_selection()

    def update_selection(self):
        selected = self.selected_id() is not None
        self.edit_button.setEnabled(selected)
        self.delete_button.setEnabled(selected)

    def toggle_dates(self, enabled):
        self.start.setEnabled(enabled)
        self.end.setEnabled(enabled)
        self.load_tasks()

    def load_groups(self, select=None):
        old = self.group.currentData() if select is None else select
        filtered = self.filter_group.currentData()
        self.group.clear()
        self.filter_group.blockSignals(True)
        self.filter_group.clear()
        self.filter_group.addItem("All groups", None)
        for row in self.store.groups():
            self.group.addItem(row["name"], row["id"])
            self.filter_group.addItem(row["name"], row["id"])
        index = self.group.findData(old)
        if index >= 0:
            self.group.setCurrentIndex(index)
        index = self.filter_group.findData(filtered)
        self.filter_group.setCurrentIndex(max(0, index))
        self.filter_group.blockSignals(False)
        self.save_button.setEnabled(self.group.count() > 0)

    def add_group(self):
        name, ok = QInputDialog.getText(self, "New group", "Group name:")
        if ok:
            try:
                self.load_groups(self.store.add_group(name))
                self.load_tasks()
            except (ValueError, sqlite3.Error) as error:
                self.status.setText(str(error))

    def load_tasks(self, *_):
        try:
            start = end = None
            if self.date_filter.isChecked():
                start = self.start.date().toString(Qt.ISODate)
                end = self.end.date().toString(Qt.ISODate)
                if start > end:
                    self.status.setText("Start date must not be after end date.")
                    return
            self.visible_rows = self.store.tasks(self.filter_group.currentData(), self.search.text(), start, end)
            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(self.visible_rows))
            for r, row in enumerate(self.visible_rows):
                for c, value in enumerate(display_values(row)):
                    item = QTableWidgetItem()
                    item.setData(Qt.DisplayRole, value if value is not None else "")
                    item.setData(Qt.UserRole, row["id"])
                    self.table.setItem(r, c, item)
            self.table.setSortingEnabled(True)
            for key, value in summarize(self.visible_rows).items():
                self.metrics[key].setText("—" if value is None else f"{value:.1f}" if isinstance(value, float) else str(value))
            self.status.setText(f"{len(self.visible_rows)} matching tasks · statistics reflect current filters.")
            self.update_selection()
        except sqlite3.Error as error:
            self.status.setText(str(error))

    def selected_id(self):
        items = self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def save_task(self):
        try:
            task = Task(self.group.currentData(), self.number.value(), self.title_input.text(),
                        self.completed.dateTime().toString("yyyy-MM-ddTHH:mm:ss"),
                        self.duration.value(), self.focus.value(), self.grade.value(),
                        self.reason.toPlainText(), self.workout.value())
            self.store.save_task(task, self.edit_id)
            self.reset_form()
            self.load_tasks()
            self.status.setText("Task saved.")
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))

    def edit_selected(self, *_):
        task_id = self.selected_id()
        if task_id is None:
            return
        try:
            row = self.store.get_task(task_id)
            completed = QDateTime.fromString(row["date_time"] or "", Qt.ISODate)
            # Do not silently clamp invalid legacy values on edit.
            if not completed.isValid() or any(not isinstance(row[key], int) or not widget.minimum() <= row[key] <= widget.maximum()
                    for key, widget in (("task_number", self.number), ("duration_minutes", self.duration),
                                        ("focus_rate", self.focus), ("output_grade", self.grade), ("workout_minutes", self.workout))):
                raise ValueError("This legacy record has invalid values; edit is blocked to avoid silently changing data.")
            self.edit_id = task_id
            self.group.setCurrentIndex(self.group.findData(row["group_id"]))
            self.number.setValue(row["task_number"])
            self.title_input.setText(row["title"] or "")
            self.completed.setDateTime(completed)
            self.duration.setValue(row["duration_minutes"])
            self.focus.setValue(row["focus_rate"])
            self.grade.setValue(row["output_grade"])
            self.workout.setValue(row["workout_minutes"])
            self.reason.setPlainText(row["grade_reason"] or "")
            self.mode_label.setText(f"Editing task ID {task_id}")
            self.save_button.setText("Save changes")
            self.cancel_button.setEnabled(True)
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))

    def reset_form(self):
        self.edit_id = None
        self.mode_label.setText("New task")
        self.save_button.setText("Add task")
        self.cancel_button.setEnabled(False)
        self.number.setValue(0)
        self.title_input.clear()
        self.completed.setDateTime(QDateTime.currentDateTime())
        self.duration.setValue(30)
        self.focus.setValue(5)
        self.grade.setValue(5)
        self.workout.setValue(0)
        self.reason.clear()

    def delete_selected(self):
        task_id = self.selected_id()
        if task_id is None:
            return
        if QMessageBox.question(self, "Delete task", "Permanently delete the selected task?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            self.store.delete_task(task_id)
            if self.edit_id == task_id:
                self.reset_form()
            self.load_tasks()
            self.status.setText("Task deleted.")
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))

    def export_csv(self):
        if self.date_filter.isChecked() and self.start.date() > self.end.date():
            self.status.setText("Correct the date range before exporting.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export filtered tasks", "tasks.csv", "CSV files (*.csv)")
        if path:
            try:
                self.store.export(path, self.visible_rows)
                self.status.setText(f"Exported {len(self.visible_rows)} tasks.")
            except (ValueError, OSError, sqlite3.Error) as error:
                self.status.setText(str(error))

    def closeEvent(self, event):
        self.store.close()
        super().closeEvent(event)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, help="Explicit database path")
    args = parser.parse_args(argv)
    app = QApplication([sys.argv[0]])
    app.setOrganizationName("DailyTaskTrackerPortfolio")
    app.setApplicationName("DailyTaskTrackerPublic")
    try:
        path = args.db
        if path is None:
            directory = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
            path = directory / "tasks.db"
        store = TaskStore(path)
        window = TaskTracker(store)
    except (OSError, sqlite3.Error, ValueError) as error:
        QMessageBox.critical(None, "Cannot start tracker", str(error))
        return 1
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
