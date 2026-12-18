import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QHBoxLayout, QMessageBox,
    QHeaderView, QAbstractItemView,
)


def systemctl(*args):
    result = subprocess.run(["systemctl", "--no-pager", *args],
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "systemctl failed")
    return result.stdout


def inventory():
    files = json.loads(systemctl("list-unit-files", "--type=service", "-o", "json"))
    rows = {f["unit_file"]: ("Unknown", f["state"], "") for f in files}
    try:
        units = json.loads(systemctl("list-units", "--all", "--type=service", "-o", "json"))
    except RuntimeError as error:
        return rows, str(error)
    for name, (_, startup, _) in rows.items():
        rows[name] = ("Unloaded", startup, "")
    for unit in units:
        name = unit["unit"]
        rows[name] = (unit["sub"].capitalize(), rows.get(name, (None, "—"))[1],
                      unit["description"])
    return rows, ""


class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Relay • Linux services")
        self.resize(1060, 690)
        self.pool = ThreadPoolExecutor(1)
        self.rows = {}
        self.busy = False
        self.error = ""
        self.setStyleSheet("""
            QWidget {background:#f3f6fa;color:#192e46;font:14px 'DejaVu Sans'}
            QPushButton,QComboBox,QLineEdit {background:white;border:1px solid #d5dee8;
                border-radius:7px;padding:10px 16px}
            QPushButton:hover {border-color:#008474}
            QPushButton#primary {background:#00796b;color:white}
            QPushButton:disabled,QPushButton#primary:disabled {background:#e6ebf1;color:#758398}
            QLabel#title {font-size:30px;font-weight:bold}
            QLabel#brand {color:#00796b;font-weight:bold;letter-spacing:2px}
            QLabel#card {background:white;border-radius:10px;padding:17px;font-size:18px}
            QTableWidget {background:white;border:1px solid #dbe3ec;border-radius:8px;
                selection-background-color:#d6f4ed;selection-color:#143c3a;outline:0}
            QHeaderView::section {background:#e6edf5;color:#475d74;border:none;
                padding:11px;font-weight:bold}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(16)

        def line(*widgets):
            bar = QHBoxLayout()
            for w in widgets:
                bar.addWidget(w)
            layout.addLayout(bar)

        layout.addWidget(QLabel("RELAY    /    LINUX", objectName="brand"))
        self.refresh = QPushButton("Refresh")
        self.refresh.clicked.connect(lambda: self.load())
        line(QLabel("System services", objectName="title"), self.refresh)
        self.cards = [QLabel(objectName="card") for _ in range(3)]
        line(*self.cards)
        self.search = QLineEdit(placeholderText="Search services or descriptions…")
        self.search.setClearButtonEnabled(True)
        self.state = QComboBox()
        self.state.addItem("All states")
        line(self.search, self.state)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Service", "State", "Startup", "Description"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setColumnWidth(0, 345)
        self.table.setColumnWidth(1, 140)
        self.table.setColumnWidth(2, 150)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.count = QLabel()
        self.buttons = [QPushButton(a) for a in ("Start", "Stop", "Restart")]
        self.buttons[0].setObjectName("primary")
        line(self.count, *self.buttons)
        for button in self.buttons:
            button.clicked.connect(lambda checked, b=button: self.change(b.text()))
        self.search.textChanged.connect(self.render)
        self.state.currentIndexChanged.connect(self.render)
        self.table.itemSelectionChanged.connect(self.controls)
        self.load()

    def selected(self):
        item = self.table.item(self.table.currentRow(), 0)
        return item.text() if item and self.table.selectedItems() else None

    def controls(self):
        name = self.selected()
        allowed = bool(name and not self.busy and not self.error and "@.service" not in name)
        state = self.rows[name][0] if name in self.rows else ""
        for button in self.buttons:
            button.setEnabled(allowed and (state not in ("Dead", "Failed", "Unloaded")
                              if button.text() == "Stop" else True))
        self.refresh.setEnabled(not self.busy)

    def change(self, action):
        name = self.selected()
        if name and QMessageBox.question(self, "Confirm service change",
                f"{action} {name}?\nDependent services may be affected.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self.load((action.lower(), "--", name))

    def load(self, command=None):
        self.busy = True
        self.controls()
        self.note.setText("Working…")

        def work():
            if command:
                systemctl(*command)
            return inventory()

        future = self.pool.submit(work)

        def finish():
            if not future.done():
                QTimer.singleShot(50, self, finish)
                return
            try:
                self.rows, self.error = future.result()
                self.note.setText("Read only • " + self.error if self.error else
                                  "Updated " + datetime.now().strftime("%H:%M:%S"))
            except Exception as error:
                self.error = str(error)
                self.note.setText(f"Refresh required • {error}")
            self.busy = False
            old = self.state.currentText()
            self.state.blockSignals(True)
            self.state.clear()
            self.state.addItems(["All states"] + sorted({r[0] for r in self.rows.values()}))
            self.state.setCurrentText(old)
            self.state.blockSignals(False)
            for card, label in zip(self.cards, ("Total", "Running", "Failed")):
                value = len(self.rows) if label == "Total" else (
                    "—" if self.error else sum(r[0] == label for r in self.rows.values()))
                card.setText(f"{label}     <b>{value}</b>")
            self.render()

        finish()

    def render(self):
        old = self.selected()
        query = self.search.text().casefold()
        self.table.setRowCount(0)
        for name, data in sorted(self.rows.items()):
            if self.state.currentIndex() > 0 and data[0] != self.state.currentText():
                continue
            if query not in (name + " " + data[2]).casefold():
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column, value in enumerate((name, *data)):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if column == 1 and value in ("Running", "Failed"):
                    from PySide6.QtGui import QColor
                    item.setForeground(QColor("#00796b" if value == "Running" else "#bf3446"))
                self.table.setItem(row, column, item)
            if old == name:
                self.table.selectRow(row)
        self.count.setText(f"{self.table.rowCount()} services shown")
        self.controls()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Dashboard()
    window.show()
    sys.exit(app.exec())
