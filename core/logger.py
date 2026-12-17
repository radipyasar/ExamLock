"""The second consumer thread: it writes log entries into SQLite in groups
(one transaction and one commit per group, not one per entry)."""
import sqlite3
import threading
import time

from core.bounded_buffer import STOP

SCHEMA = """CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY,
    session TEXT,
    time REAL,
    kind TEXT,
    name TEXT,
    detail TEXT,
    reaction_ms REAL)"""
# ^ One table. session = when the exam started, so many exams can share the
#   same database file and still be told apart.


class Logger(threading.Thread):
    def __init__(self, buffer, db_path, session, batch_size=50, max_wait=0.5,
                 on_entry=None):
        super().__init__(name="logger", daemon=True)
        self.buffer = buffer
        self.db_path = db_path
        self.session = session
        self.batch_size = batch_size
        self.max_wait = max_wait
        self.on_entry = on_entry
        self.commits = 0
        self.written = 0
    # ^ A group is written when it has 50 entries, or when the oldest entry
    #   has waited 0.5 s, whichever comes first. on_entry is a function that
    #   is told about every entry (the window uses it to show the live log).

    def run(self):
        db = sqlite3.connect(self.db_path)
        db.execute(SCHEMA)
        db.commit()
        # ^ The connection is made INSIDE this thread: a SQLite connection
        #   should only be used by the thread that created it.
        pending = []
        last_write = time.monotonic()
        while True:
            entry = self.buffer.get(timeout=self.max_wait)
            if entry == STOP:
                break
            if entry is not None:
                pending.append(entry)
                self.tell(entry)
            due = time.monotonic() - last_write >= self.max_wait
            if pending and (len(pending) >= self.batch_size or due):
                self.write(db, pending)
                pending = []
                last_write = time.monotonic()
        if pending:
            self.write(db, pending)
        db.close()
        # ^ The consumer loop: collect entries, write them as a group. On STOP
        #   the last entries are written before the thread ends.

    def tell(self, entry):
        if self.on_entry:
            try:
                self.on_entry(entry)
            except Exception:
                pass
    # ^ A problem in the window must never stop the logging.

    def write(self, db, entries):
        rows = [(self.session, e["time"], e["kind"], e["name"], e["detail"],
                 e["reaction_ms"]) for e in entries]
        with db:
            db.executemany("INSERT INTO log (session, time, kind, name, detail, "
                           "reaction_ms) VALUES (?, ?, ?, ?, ?, ?)", rows)
        self.commits += 1
        self.written += len(rows)
        # ^ 'with db:' = one transaction: all rows are saved together with ONE
        #   commit. Each commit makes SQLite force the data onto the disk
        #   (a slow system call, fsync), so fewer commits = much faster.
