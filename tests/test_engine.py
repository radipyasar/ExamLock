"""Tests for the whole engine (watchers, buffers, enforcer, logger) with a FAKE
operating system, so no real program is ever frozen or closed."""
import contextlib
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.engine import ExamEngine  # noqa: E402


class FakeSystem:
    """Pretends to be the OS layer (core/system.py) and remembers every action."""

    def __init__(self):
        self.lock = threading.Lock()
        self.procs = {1: (0, "explorer.exe"), 2: (1, "code.exe"),
                      3: (1, "discord.exe")}
        self.paths = {}
        self.drives = set()
        self.clip_number, self.clip_data = 1, False
        self.clipboard_failures = 0
        self.frozen, self.killed, self.resumed, self.ejected = [], [], [], []
        self.cleared = 0
    # ^ Three processes are already "running" before the exam starts.

    def start_process(self, pid, ppid, name, path=None):
        with self.lock:
            self.procs[pid] = (ppid, name)
            self.paths[pid] = path or "C:\\Apps\\" + name

    def list_processes(self):
        with self.lock:
            return dict(self.procs)

    def process_details(self, pid):
        with self.lock:
            path = self.paths.get(pid, "C:\\Apps\\x.exe")
        return {"path": path, "start": time.time() - 0.05, "same_session": True}

    def freeze(self, pid):
        self.frozen.append(pid)
        return True

    def resume(self, pid):
        self.resumed.append(pid)
        return True

    def kill(self, pid):
        with self.lock:
            self.procs.pop(pid, None)
        self.killed.append(pid)
        return True

    def removable_drives(self):
        with self.lock:
            return set(self.drives)

    def eject_drive(self, drive):
        with self.lock:
            self.drives.discard(drive)
        self.ejected.append(drive)
        return True, "ejected"

    def clipboard_sequence(self):
        if self.clipboard_failures > 0:
            self.clipboard_failures -= 1
            raise OSError("pretend the clipboard call failed")
        return self.clip_number

    def clipboard_has_data(self):
        return self.clip_data

    def clear_clipboard(self):
        self.clip_data = False
        self.clip_number += 1
        self.cleared += 1
        return True

    def copy_something(self):
        self.clip_data = True
        self.clip_number += 1

    def is_admin(self):
        return False


SETTINGS = {"allowed": ["code.exe", "python.exe"],
            "blocked": ["notepad.exe", "chrome.exe", "discord.exe"],
            "allow_children": True, "block_unknown": True, "close_blocked": True,
            "block_usb": True,
            "block_clipboard": True, "scan_fast_ms": 20, "scan_slow_ms": 20,
            "calm_after_s": 1}
# ^ Fast checks (every 20 ms) so the tests finish quickly.


def wait_until(condition, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


class EngineTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "log.db")
        self.fake = FakeSystem()
        self.entries = []

    def tearDown(self):
        self.tmp.cleanup()

    def make_engine(self, **changes):
        settings = dict(SETTINGS, **changes)
        return ExamEngine(settings, sysapi=self.fake, db_path=self.db,
                          on_entry=self.entries.append)

    def test_full_exam(self):
        engine = self.make_engine()
        engine.start()
        time.sleep(0.1)
        self.fake.start_process(10, 1, "notepad.exe")        # blocked list
        self.fake.start_process(11, 2, "helper.exe")         # child of VS Code
        self.fake.start_process(12, 2, "chrome.exe")         # blocked list wins
        self.fake.start_process(13, 1, "game.exe")           # not allowed
        self.fake.start_process(14, 1, "svchost.exe")        # Windows: ignored
        self.fake.start_process(15, 1, "cmd.exe", r"C:\Windows\System32\cmd.exe")
        self.fake.drives.add("E:")
        self.fake.copy_something()
        self.assertTrue(wait_until(lambda: len(self.fake.killed) == 3))
        self.assertTrue(wait_until(lambda: self.fake.ejected == ["E:"]))
        self.assertTrue(wait_until(lambda: self.fake.cleared == 2))
        time.sleep(0.3)
        engine.stop()
        # ^ Six new processes, one USB drive and one copy during the exam.
        #   cleared == 2: once at the start and once for the copy (and NOT
        #   again and again: emptying it ourselves is not a new copy).

        self.assertEqual(sorted(self.fake.killed), [10, 12, 13])
        self.assertNotIn(3, self.fake.frozen)
        # ^ The three blocked apps were closed. discord.exe (PID 3) was open
        #   before the start, so it was never touched.
        r = engine.report()
        self.assertEqual((r["blocked"], r["allowed"], r["usb"], r["clipboard"]),
                         (3, 1, 1, 1))
        self.assertIsNotNone(r["reaction_avg"])
        kinds = [e["kind"] for e in self.entries]
        self.assertIn("warning", kinds)
        self.assertEqual(kinds[0], "started")
        self.assertEqual(kinds[-1], "stopped")
        # ^ The report numbers, and the live log (first and last entries, plus
        #   the warning about discord.exe being open before the start).
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            saved = db.execute("SELECT COUNT(*) FROM log").fetchone()[0]
        self.assertEqual(saved, len(self.entries))
        self.assertEqual(r["written"], saved)
        # ^ Every entry that was shown was also saved in SQLite. (closing()
        #   closes the connection, so Windows can delete the temporary file.)

    def test_frozen_apps_wait_for_the_teacher(self):
        engine = self.make_engine(close_blocked=False)
        engine.start()
        time.sleep(0.1)
        self.fake.start_process(20, 1, "game.exe")
        self.fake.start_process(21, 1, "quiz.exe")
        self.assertTrue(wait_until(lambda: len(self.fake.frozen) == 2))
        self.assertEqual(self.fake.killed, [])
        self.assertTrue(engine.allow_app("game.exe", 20))
        self.assertEqual(self.fake.resumed, [20])
        self.fake.start_process(22, 1, "game.exe")
        time.sleep(0.3)
        engine.stop()
        self.assertNotIn(22, self.fake.frozen)
        self.assertIn(21, self.fake.resumed)
        # ^ Frozen apps are not closed. The teacher allows game.exe: it is
        #   unfrozen at once, and the next game.exe is allowed. quiz.exe is
        #   still frozen when the exam stops, so stop() unfreezes it.

    def test_a_failing_check_is_logged_and_retried(self):
        engine = self.make_engine()
        engine.start()
        time.sleep(0.1)
        self.fake.clipboard_failures = 2
        self.assertTrue(wait_until(lambda: any(e["kind"] == "error"
                                               for e in self.entries)))
        time.sleep(0.6)
        self.fake.copy_something()
        self.assertTrue(wait_until(lambda: self.fake.cleared == 2))
        engine.stop()
        # ^ The clipboard call fails twice: each failure appears in the log as
        #   an error, and the watcher keeps going, so the next copy is still
        #   blocked (cleared: once at the start, once for the copy).

    def test_full_buffer_loses_nothing(self):
        engine = self.make_engine()
        engine.start()
        time.sleep(0.1)
        for pid in range(100, 300):
            self.fake.start_process(pid, 1, "game.exe")
        self.assertTrue(wait_until(lambda: len(self.fake.killed) == 200, 10))
        engine.stop()
        self.assertEqual(len(set(self.fake.killed)), 200)
        # ^ 200 new processes at once, with only 64 slots in the event buffer.
        #   Every one of them is still blocked exactly once.


if __name__ == "__main__":
    unittest.main(verbosity=2)
