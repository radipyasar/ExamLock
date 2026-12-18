"""The consumer thread: it takes events out of the event buffer and acts on them
(freeze and close apps, eject USB drives, empty the clipboard)."""
import threading
import time

from core import policy
from core.bounded_buffer import STOP
from core.sync import RankedLock

FROZEN_RANK = 2
STATS_RANK = 3
# ^ Lock order: rules (1) -> frozen list (2) -> stats (3).


def make_entry(kind, name, detail, reaction_ms=None, pid=None):
    """One line of the log (it goes to the log buffer, then to SQLite)."""
    return {"time": time.time(), "kind": kind, "name": name, "detail": detail,
            "reaction_ms": reaction_ms, "pid": pid}
# ^ pid is only used by the window (to allow or close a frozen app).


class Stats:
    """Counters for the report. The enforcer writes them, the window reads them."""

    def __init__(self):
        self.lock = RankedLock(STATS_RANK, "stats")
        self.counts = {"blocked": 0, "allowed": 0, "usb": 0, "clipboard": 0,
                       "failed": 0, "allowed_by_teacher": 0}
        self.reactions = []

    def add(self, kind, reaction_ms=None):
        with self.lock:
            self.counts[kind] += 1
            if reaction_ms is not None:
                self.reactions.append(reaction_ms)
    # ^ Two threads can use the stats at the same time (the enforcer adds,
    #   the window reads), so every use goes through the lock.

    def snapshot(self):
        with self.lock:
            numbers = dict(self.counts)
            times = list(self.reactions)
        numbers["reaction_avg"] = sum(times) / len(times) if times else None
        numbers["reaction_min"] = min(times) if times else None
        numbers["reaction_max"] = max(times) if times else None
        return numbers
    # ^ Copy the numbers while holding the lock (fast), then do the maths
    #   after releasing it, so the enforcer is not kept waiting.


class Enforcer(threading.Thread):
    """The only thread that freezes or closes processes, ejects drives and
    empties the clipboard."""

    def __init__(self, events, log_buffer, rules, stats, sysapi):
        super().__init__(name="enforcer", daemon=True)
        self.events = events
        self.log_buffer = log_buffer
        self.rules = rules
        self.stats = stats
        self.sys = sysapi
        self.approved = set()
        self.frozen = {}
        self.frozen_lock = RankedLock(FROZEN_RANK, "frozen")
        self.usb_done = set()
    # ^ approved = PIDs of new processes we allowed (their children may be
    #   allowed too). frozen = {pid: name} of apps we froze but did not close.
    #   usb_done = drives already ejected or reported (no second log line).

    def log(self, kind, name, detail, reaction_ms=None, pid=None):
        self.log_buffer.put(make_entry(kind, name, detail, reaction_ms, pid))
    # ^ The enforcer is a PRODUCER for the second buffer (the log buffer).

    def run(self):
        while True:
            event = self.events.get(timeout=2.0)
            if event is None:
                self.forget_ended()
                continue
            if event == STOP:
                break
            try:
                if event["type"] == "process":
                    self.on_process(event)
                elif event["type"] == "usb":
                    self.on_usb(event)
                elif event["type"] == "clipboard":
                    self.on_clipboard(event)
                elif event["type"] == "error":
                    self.log("error", event["name"], event["detail"])
            except Exception as error:
                self.log("error", event.get("name", ""),
                         f"{type(error).__name__}: {error}")
    # ^ The consumer loop. get() sleeps until an event arrives. After 2 quiet
    #   seconds it returns None and we tidy up. STOP ends the thread. Errors
    #   (from a watcher, or while handling an event) are logged and never stop
    #   the whole lockdown.

    def forget_ended(self):
        running = self.sys.list_processes()
        self.approved.intersection_update(running)

    def on_process(self, event):
        pid = event["pid"]
        details = self.sys.process_details(pid)
        proc = policy.NewProcess(pid=pid, name=event["name"],
                                 parent_name=event["parent_name"],
                                 parent_approved=event["ppid"] in self.approved,
                                 path=details["path"],
                                 same_session=details["same_session"])
        verdict, reason = self.rules.decide(proc)
        # ^ Only NEW processes get these (slower) details: the full path, the
        #   start time and the session. Then the rules decide (a READ).
        if verdict == policy.ALLOW:
            self.approved.add(pid)
            self.stats.add("allowed")
            self.log("allowed", proc.name, reason, pid=pid)
        elif verdict == policy.BLOCK:
            self.block(proc, details["start"], reason)
        # ^ IGNORE (Windows itself, services, other users): we do nothing.

    def block(self, proc, started, reason):
        if not self.sys.freeze(proc.pid):
            self.stats.add("failed")
            self.log("failed", proc.name,
                     f"{reason}; could NOT freeze it (run as administrator?)",
                     pid=proc.pid)
            return
        reaction_ms = (time.time() - started) * 1000 if started else None
        # ^ Freeze FIRST: one system call stops all its threads at once, so
        #   the window cannot even be used. The reaction time is measured
        #   from the moment the OS created the process to this moment.
        if self.rules.option("close_blocked") and self.sys.kill(proc.pid):
            detail = f"{reason}; frozen, then closed"
        else:
            with self.frozen_lock:
                self.frozen[proc.pid] = proc.name
            detail = f"{reason}; frozen (the teacher can allow or close it)"
        # ^ Then close it, or keep it frozen if the teacher wants to decide
        #   (or if closing failed).
        self.stats.add("blocked", reaction_ms)
        self.log("blocked", proc.name, detail, reaction_ms, proc.pid)

    def on_usb(self, event):
        drive = event["name"]
        if event.get("try", 1) == 1:
            self.usb_done.discard(drive)
        if drive in self.usb_done:
            return
        # ^ Try 1 = the stick was just plugged in, so it starts fresh. A stick
        #   that was already ejected or reported is not handled again.
        if self.rules.option("block_usb"):
            ok, message = self.sys.eject_drive(drive)
            if not ok and not event.get("last_try", True):
                return
        else:
            message = "USB drive found (USB blocking is off)"
        # ^ If the eject failed and more tries are coming, we say nothing yet:
        #   the watcher sends the stick again in 2 s. Only a success, or the
        #   LAST failed try, is logged, so the teacher sees one line per stick.
        self.usb_done.add(drive)
        self.stats.add("usb")
        self.log("usb", drive, message)

    def on_clipboard(self, event):
        if self.rules.option("block_clipboard"):
            done = self.sys.clear_clipboard()
            message = "copy blocked: clipboard emptied" if done else \
                "could not empty the clipboard"
        else:
            message = "something was copied (copy blocking is off)"
        self.stats.add("clipboard")
        self.log("clipboard", "", message)

    # ------------------------------------------- called by the teacher's window
    def close_frozen(self, pid):
        """Close an app that is waiting frozen."""
        with self.frozen_lock:
            name = self.frozen.pop(pid, None)
        return name is not None and self.sys.kill(pid)

    def release_all(self):
        """At the end of the exam: unfreeze every app that is still frozen."""
        with self.frozen_lock:
            pids = list(self.frozen)
            self.frozen.clear()
        for pid in pids:
            self.sys.resume(pid)
        return len(pids)
    # ^ Safety: the lockdown never leaves a frozen program behind.
