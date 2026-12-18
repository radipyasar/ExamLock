"""Lab Exam Lockdown: the teacher's window (Day 3)."""
import csv
import os
import sqlite3
import sys
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QGroupBox,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QMainWindow, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

import config
from core import system
from core.engine import ExamEngine
from core.sync import SingleInstance

ROW_COLOURS = {"blocked": "#FDE2E1", "failed": "#F9C0BC", "error": "#F9C0BC",
               "allowed": "#E3F6E8", "usb": "#FFE9CC", "clipboard": "#FFF4CC",
               "warning": "#FFF4CC", "started": "#E4ECF7", "stopped": "#E4ECF7"}
OPTIONS = [("block_unknown",
            "Block every app that is not allowed (untick = only the blocked list)"),
           ("allow_children", "Allow apps started by an allowed app"),
           ("close_blocked", "Close blocked apps (untick = keep them frozen)"),
           ("block_usb", "Eject USB drives"),
           ("block_clipboard", "Block copy and paste (empty the clipboard)")]
# ^ A colour for each kind of log line, and the five options with their labels.


class Bridge(QObject):
    """Carries log entries from the logger thread to the window (UI) thread."""
    entry = Signal(object)
# ^ Widgets may only be changed by the UI thread. The logger thread calls
#   bridge.entry.emit(entry); Qt queues it, and the UI thread runs add_row().


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lab Exam Lockdown - teacher panel")
        self.resize(1180, 720)
        self.settings = config.load()
        self.bridge = Bridge()
        self.bridge.entry.connect(self.add_row)
        self.engine = ExamEngine(self.settings, on_entry=self.bridge.entry.emit)
        self.allowed_to_close = False
        # ^ One engine for the whole time the window is open. Every exam
        #   (Start ... Stop) gets fresh threads and buffers inside it.

        self.status = QLabel()
        self.status.setStyleSheet("font-size: 20px; font-weight: bold; padding: 6px;")
        admin = system.is_admin()
        admin_label = QLabel("Administrator: yes" if admin else
                             "Administrator: NO (USB eject and admin apps need it)")
        admin_label.setStyleSheet("color: %s;" % ("#1A7F37" if admin else "#B42318"))
        top = QHBoxLayout()
        top.addWidget(self.status, 1)
        top.addWidget(admin_label)
        # ^ The top line: the big status text and whether we run as admin.

        left = QVBoxLayout()
        self.allowed_list, allowed_box = self.make_list_box(
            "Allowed apps", "allowed", "e.g. code.exe")
        self.blocked_list, blocked_box = self.make_list_box(
            "Always blocked (even if an allowed app starts them)", "blocked",
            "e.g. chrome.exe")
        left.addWidget(allowed_box)
        left.addWidget(blocked_box)
        options_box = QGroupBox("Options")
        options_layout = QVBoxLayout(options_box)
        self.checks = {}
        for key, label in OPTIONS:
            box = QCheckBox(label)
            box.setChecked(self.settings[key])
            box.toggled.connect(self.save_rules)
            options_layout.addWidget(box)
            self.checks[key] = box
        password_button = QPushButton("Change password")
        password_button.clicked.connect(self.change_password)
        options_layout.addWidget(password_button)
        left.addWidget(options_box)
        # ^ The left side: the two lists and the options. Every change is
        #   saved and given to the engine at once (see save_rules).

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Time", "What", "App", "Details",
                                              "Reaction"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        for column in (0, 1, 2, 4):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        # ^ The live log: one row per entry, newest at the bottom.
        allow_button = QPushButton("Allow selected app")
        allow_button.clicked.connect(self.allow_selected)
        close_button = QPushButton("Close selected app")
        close_button.clicked.connect(self.close_selected)
        export_button = QPushButton("Export log (CSV)")
        export_button.clicked.connect(self.export_csv)
        row_buttons = QHBoxLayout()
        for button in (allow_button, close_button, export_button):
            row_buttons.addWidget(button)
        row_buttons.addStretch(1)
        self.report = QLabel("Press Start to begin the exam.")
        self.report.setWordWrap(True)
        self.report.setStyleSheet("background: #F6F8FA; color: #1F2328; padding: 8px;")
        # ^ Dark text on the light box, so it can be read in Windows dark mode too.
        right = QVBoxLayout()
        right.addWidget(QLabel("Live log"))
        right.addWidget(self.table, 1)
        right.addLayout(row_buttons)
        right.addWidget(self.report)
        # ^ The right side: the log, three buttons and the report numbers.

        self.start_button = QPushButton("Start exam")
        self.stop_button = QPushButton("Stop exam")
        for button, colour in ((self.start_button, "#1A7F37"),
                               (self.stop_button, "#B42318")):
            button.setMinimumHeight(40)
            button.setStyleSheet(
                f"QPushButton {{ background: {colour}; color: white; font-size: "
                "15px; font-weight: bold; } QPushButton:disabled { background: "
                "#D0D7DE; color: #8C959F; }")
        self.start_button.clicked.connect(self.start_exam)
        self.stop_button.clicked.connect(self.stop_exam)
        bottom = QHBoxLayout()
        bottom.addWidget(self.start_button)
        bottom.addWidget(self.stop_button)

        middle = QHBoxLayout()
        middle.addLayout(left, 2)
        middle.addLayout(right, 5)
        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addLayout(middle, 1)
        layout.addLayout(bottom)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)
        # ^ Put everything together: top line, the two sides, the two buttons.

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(500)
        self.refresh()
        # ^ Every 500 ms the window asks the engine for new numbers.

    # ------------------------------------------------------------ the two lists
    def make_list_box(self, title, key, hint):
        box = QGroupBox(title)
        layout = QVBoxLayout(box)
        widget = QListWidget()
        widget.addItems(sorted(self.settings[key]))
        name_field = QLineEdit()
        name_field.setPlaceholderText(hint)
        add_button = QPushButton("Add")
        remove_button = QPushButton("Remove")
        add_button.clicked.connect(lambda: self.add_name(key, widget, name_field))
        name_field.returnPressed.connect(lambda: self.add_name(key, widget, name_field))
        remove_button.clicked.connect(lambda: self.remove_name(key, widget))
        row = QHBoxLayout()
        row.addWidget(name_field, 1)
        row.addWidget(add_button)
        row.addWidget(remove_button)
        layout.addWidget(widget)
        layout.addLayout(row)
        return widget, box
    # ^ One box = a list, a text field and Add / Remove buttons. Both lists
    #   are made by this one function.

    def add_name(self, key, widget, name_field):
        name = name_field.text().strip().lower()
        if not name:
            return
        if not name.endswith(".exe") and os.name == "nt":
            name += ".exe"
        if name not in self.settings[key]:
            self.settings[key].append(name)
            widget.addItem(name)
            widget.sortItems()
            self.save_rules()
        name_field.clear()
    # ^ On Windows ".exe" is added if you forget it (chrome -> chrome.exe).

    def remove_name(self, key, widget):
        for item in widget.selectedItems():
            self.settings[key].remove(item.text())
            widget.takeItem(widget.row(item))
        self.save_rules()

    def save_rules(self):
        for key, box in self.checks.items():
            self.settings[key] = box.isChecked()
        config.save(self.settings)
        self.engine.rules.load(self.settings)
    # ^ THE WRITER: save the settings, then load them into the shared rules
    #   under the write lock. During an exam this waits only for the readers
    #   already inside, because the lock gives writers priority.

    def refresh_lists(self):
        for key, widget in (("allowed", self.allowed_list),
                            ("blocked", self.blocked_list)):
            widget.clear()
            widget.addItems(sorted(self.settings[key]))

    # ----------------------------------------------------------- start and stop
    def start_exam(self):
        self.table.setRowCount(0)
        self.engine.start()
        self.refresh()

    def ask_password(self, question):
        text, ok = QInputDialog.getText(self, "Teacher password", question,
                                        QLineEdit.Password)
        if ok and config.check_password(self.settings, text):
            return True
        if ok:
            QMessageBox.warning(self, "Wrong password", "That password is wrong.")
        return False
    # ^ QLineEdit.Password shows dots instead of the letters.

    def stop_exam(self):
        if self.engine.running and self.ask_password("Password to stop the exam:"):
            self.engine.stop()
            self.refresh()

    def closeEvent(self, event):
        if self.engine.running and not self.allowed_to_close:
            if not self.ask_password("The exam is running. Password to quit:"):
                event.ignore()
                return
            self.engine.stop()
        event.accept()
    # ^ Closing the window during an exam also needs the password; without it
    #   the close is ignored and the lockdown keeps running.

    def change_password(self):
        if not self.ask_password("Current password:"):
            return
        new, ok = QInputDialog.getText(self, "New password", "New password:",
                                       QLineEdit.Password)
        again, ok2 = QInputDialog.getText(self, "New password", "Type it again:",
                                          QLineEdit.Password)
        if ok and ok2 and new and new == again:
            config.set_password(self.settings, new)
            config.save(self.settings)
            QMessageBox.information(self, "Password", "The password was changed.")
        elif ok and ok2:
            QMessageBox.warning(self, "Password", "The two passwords were not the "
                                "same (or empty). Nothing was changed.")

    # ------------------------------------------------------------- the live log
    def add_row(self, entry):
        if self.table.rowCount() >= 1000:
            self.table.removeRow(0)
        row = self.table.rowCount()
        self.table.insertRow(row)
        clock = time.strftime("%H:%M:%S", time.localtime(entry["time"]))
        ms = entry["reaction_ms"]
        values = [clock, entry["kind"], entry["name"], entry["detail"],
                  "" if ms is None else f"{ms:.0f} ms"]
        colour = QColor(ROW_COLOURS.get(entry["kind"], "#FFFFFF"))
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setBackground(colour)
            item.setForeground(QColor("#1F2328"))
            self.table.setItem(row, column, item)
        # ^ Light row colours always get dark text. In Windows dark mode Qt would
        #   draw white text, which cannot be read on these light colours.
        self.table.item(row, 0).setData(Qt.UserRole, entry.get("pid"))
        self.table.scrollToBottom()
    # ^ Runs in the UI thread (through the Bridge signal). The PID is stored
    #   invisibly in the first cell, for the Allow / Close buttons.

    def selected(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "Select a row", "Click a row in the log "
                                    "first.")
            return None, None
        row = rows[0].row()
        return self.table.item(row, 2).text(), self.table.item(row, 0).data(Qt.UserRole)

    def allow_selected(self):
        name, pid = self.selected()
        if not name:
            return
        if name not in self.settings["allowed"]:
            self.settings["allowed"].append(name)
        if name in self.settings["blocked"]:
            self.settings["blocked"].remove(name)
        config.save(self.settings)
        self.refresh_lists()
        if self.engine.running:
            unfrozen = self.engine.allow_app(name, pid)
            note = " It was frozen and now runs again." if unfrozen else ""
        else:
            self.engine.rules.load(self.settings)
            note = ""
        QMessageBox.information(self, "Allowed", f"{name} is allowed now.{note}")
    # ^ allow_app() changes the rules, the frozen list and the stats together,
    #   with the three locks taken in the fixed order (see core/engine.py).

    def close_selected(self):
        name, pid = self.selected()
        if not name:
            return
        if self.engine.running and pid and self.engine.close_app(pid):
            QMessageBox.information(self, "Closed", f"{name} was closed.")
        else:
            QMessageBox.information(self, "Not frozen", f"{name} is not waiting "
                                    "frozen (it may be closed already).")

    def export_csv(self):
        if not os.path.exists(config.DB_PATH):
            QMessageBox.information(self, "Export", "There is no log yet.")
            return
        db = sqlite3.connect(config.DB_PATH)
        try:
            row = db.execute("SELECT MAX(session) FROM log").fetchone()
            session = row[0] if row else None
            rows = db.execute("SELECT time, kind, name, detail, reaction_ms FROM log "
                              "WHERE session = ? ORDER BY id", (session,)).fetchall()
        finally:
            db.close()
        if not session:
            QMessageBox.information(self, "Export", "There is no log yet.")
            return
        path = os.path.join(config.DATA_DIR, "exam_%s.csv" %
                            session.replace(":", "-").replace(" ", "_"))
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["time", "what", "app", "details", "reaction_ms"])
            for t, kind, name, detail, ms in rows:
                writer.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)),
                                 kind, name, detail, "" if ms is None else round(ms)])
        QMessageBox.information(self, "Export", f"Saved {len(rows)} rows in:\n{path}")
    # ^ Reads the newest exam from SQLite (a second connection; SQLite lets
    #   readers and the logger share the file) and writes a CSV file that
    #   opens in Excel.

    # ----------------------------------------------------------------- numbers
    def refresh(self):
        running = self.engine.running
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        if not running:
            self.status.setText("NOT RUNNING")
            self.status.setStyleSheet("font-size: 20px; font-weight: bold; "
                                      "padding: 6px; color: #57606A;")
            return
        r = self.engine.report()
        seconds = int(r["minutes"] * 60)
        self.status.setText(f"EXAM RUNNING   {seconds // 3600:02d}:"
                            f"{seconds // 60 % 60:02d}:{seconds % 60:02d}")
        self.status.setStyleSheet("font-size: 20px; font-weight: bold; "
                                  "padding: 6px; color: #B42318;")

        def ms(value):
            return "-" if value is None else f"{value:.0f} ms"

        e = r["events"]
        self.report.setText(
            f"<b>Blocked:</b> {r['blocked']} (reaction: average "
            f"{ms(r['reaction_avg'])}, fastest {ms(r['reaction_min'])}, slowest "
            f"{ms(r['reaction_max'])})  |  <b>Frozen now:</b> {r['frozen']}  |  "
            f"<b>Allowed new apps:</b> {r['allowed']}  |  <b>USB:</b> {r['usb']}  "
            f"|  <b>Copies:</b> {r['clipboard']}  |  <b>Could not stop:</b> "
            f"{r['failed']}<br><b>Process check</b> every {r['scan_ms']:.0f} ms "
            f"({r['checks']} checks)  |  <b>Event buffer:</b> at most "
            f"{e['high_water']} of {e['size']} used, full {e['full_timeouts']} "
            f"times  |  <b>Log:</b> {r['written']} entries in {r['commits']} "
            f"commits  |  <b>Rule changes:</b> {r['rules_changes']}")
    # ^ The report: the same numbers as the console version, live.


def main():
    app = QApplication(sys.argv)
    instance = SingleInstance("LabExamLockdown")
    if not instance.ok:
        QMessageBox.warning(None, "Lab Exam Lockdown", "The lockdown is already "
                            "running (only one copy is allowed).")
        return 1
    # ^ The named mutex (core/sync.py): a second copy shows this and quits.
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
