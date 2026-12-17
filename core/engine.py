"""Builds the buffers and the threads, and starts and stops one exam."""
import time

import config
from core import system
from core.bounded_buffer import STOP, BoundedBuffer
from core.enforcer import Enforcer, Stats, make_entry
from core.logger import Logger
from core.rules import ExamRules
from core.watchers import ClipboardWatcher, ProcessWatcher, UsbWatcher


class ExamEngine:
    """
    watchers (producers) --> event buffer --> enforcer (consumer, producer)
                                                   |
                                              log buffer --> logger (consumer)
    """

    def __init__(self, settings, sysapi=system, db_path=config.DB_PATH,
                 on_entry=None):
        self.settings = settings
        self.sys = sysapi
        self.db_path = db_path
        self.on_entry = on_entry
        self.rules = ExamRules(settings)
        self.running = False
        self.started_at = None
    # ^ sysapi is the OS layer (core/system.py). The tests give a fake one
    #   instead, so the whole engine can be tested without real processes.

    def log(self, kind, name, detail):
        self.logs.put(make_entry(kind, name, detail))
    # ^ The engine is one more producer for the log buffer.

    def start(self):
        if self.running:
            return
        self.session = time.strftime("%Y-%m-%d %H:%M:%S")
        self.started_at = time.time()
        self.events = BoundedBuffer(64, "events")
        self.logs = BoundedBuffer(256, "log entries")
        self.stats = Stats()
        self.logger = Logger(self.logs, self.db_path, self.session,
                             on_entry=self.on_entry)
        self.enforcer = Enforcer(self.events, self.logs, self.rules, self.stats,
                                 self.sys)
        s = self.settings
        self.watchers = [ProcessWatcher(self.events, self.sys, s["scan_fast_ms"],
                                        s["scan_slow_ms"], s["calm_after_s"]),
                         UsbWatcher(self.events, self.sys),
                         ClipboardWatcher(self.events, self.sys)]
        # ^ Two bounded buffers and five threads: 3 watchers, the enforcer
        #   and the logger. Fresh ones for every exam.
        self.logger.start()
        self.enforcer.start()
        admin = "yes" if self.sys.is_admin() else "no"
        self.log("started", "", f"exam started (administrator: {admin})")
        self.warn_already_running()
        if self.rules.option("block_clipboard") and self.sys.clear_clipboard():
            self.log("clipboard", "", "clipboard emptied at the start")
        for watcher in self.watchers:
            watcher.start()
        self.running = True
        # ^ Consumers start BEFORE producers, so no producer ever waits on a
        #   buffer that nobody empties.

    def warn_already_running(self):
        rules = self.rules.snapshot()
        names = {name for _, name in self.sys.list_processes().values()}
        for name in sorted(names & set(rules["blocked"]) - set(rules["allowed"])):
            self.log("warning", name, "was already open before the exam "
                     "(it is not touched; ask the student to close it)")
    # ^ Apps that were open BEFORE the start are never touched (they may hold
    #   unsaved work), but the teacher is told about blocked ones.

    def stop(self):
        if not self.running:
            return
        for watcher in self.watchers:
            watcher.stop()
        for watcher in self.watchers:
            watcher.join(3)
        self.events.put(STOP)
        self.enforcer.join(5)
        # ^ Stop the producers first, then send STOP down the event buffer:
        #   the enforcer handles every event still waiting, then ends.
        released = self.enforcer.release_all()
        if released:
            self.log("resumed", "", f"{released} frozen app(s) unfrozen at the end")
        self.log("stopped", "", "exam stopped")
        self.logs.put(STOP)
        self.logger.join(5)
        self.running = False
        # ^ Then the logger gets STOP, writes the last entries and ends.

    # ------------------------------------------------ the teacher's actions
    def allow_app(self, name, pid=None):
        """Allow this app from now on, and unfreeze it if it is frozen."""
        name = name.strip().lower()
        with self.rules.lock.write_lock():                  # rank 1: rules
            self.rules.allowed.add(name)
            self.rules.blocked.discard(name)
            self.rules.changes += 1
            with self.enforcer.frozen_lock:                 # rank 2: frozen list
                was_frozen = self.enforcer.frozen.pop(pid, None) is not None
                with self.stats.lock:                       # rank 3: stats
                    self.stats.counts["allowed_by_teacher"] += 1
        if was_frozen:
            self.sys.resume(pid)
        self.log("allowed", name, "allowed by the teacher" +
                 (" and unfrozen" if was_frozen else ""))
        return was_frozen
    # ^ Three shared things change together, so three locks are held, always
    #   in the order 1 -> 2 -> 3. Every other part of the app uses the same
    #   order, so no two threads can ever wait for each other in a circle.

    def close_app(self, pid):
        return self.enforcer.close_frozen(pid)

    def report(self):
        """All the numbers for the window and the console."""
        with self.rules.lock.read_lock():                   # rank 1
            numbers = self.stats.snapshot()                 # rank 3
            numbers["rules_changes"] = self.rules.changes
        # ^ Rules and stats are read at the same moment, in lock order.
        with self.enforcer.frozen_lock:                     # rank 2 (alone)
            numbers["frozen"] = len(self.enforcer.frozen)
        watcher = self.watchers[0]
        numbers.update(
            events=self.events.stats(), logs=self.logs.stats(),
            commits=self.logger.commits, written=self.logger.written,
            checks=watcher.checks, busy_s=watcher.busy_time,
            scan_ms=watcher.interval * 1000,
            minutes=(time.time() - self.started_at) / 60)
        return numbers
