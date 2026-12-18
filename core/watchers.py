"""The producer threads: they watch the OS and put events into the event buffer."""
import threading
import time


class Watcher(threading.Thread):
    """Base class: a thread that checks something, sleeps a little, checks again."""

    def __init__(self, name, buffer, sysapi, interval):
        super().__init__(name=name, daemon=True)
        self.buffer = buffer
        self.sys = sysapi
        self.interval = interval
        self.stop_event = threading.Event()
        self.checks = 0
        self.busy_time = 0.0
    # ^ daemon=True: the thread never keeps the app alive after the window
    #   closes. checks and busy_time are measured for the report.

    def stop(self):
        self.stop_event.set()

    def run(self):
        try:
            self.setup()
        except Exception as error:
            self.report_error(error)
            return
        # ^ Without its starting point (for example the list of processes that
        #   were already running) a watcher must not run at all: it reports
        #   the error and stops, so it can never judge old processes as new.
        while not self.stop_event.is_set():
            start = time.perf_counter()
            try:
                self.check()
            except Exception as error:
                self.report_error(error)
            self.busy_time += time.perf_counter() - start
            self.checks += 1
            self.stop_event.wait(self.interval)
    # ^ The loop of every watcher. A failed check never kills the thread: the
    #   error goes to the log and the next check tries again. stop_event.wait()
    #   sleeps between checks but wakes up at once when stop() is called.
    #   busy_time = the time spent working (not sleeping).

    def report_error(self, error):
        self.send({"type": "error", "name": self.name,
                   "detail": f"{type(error).__name__}: {error}"})

    def send(self, event):
        """Put one event into the buffer. False if the buffer stayed full."""
        event["seen"] = time.time()
        return self.buffer.put(event, timeout=0.2)
    # ^ The producer side of producer-consumer. If the buffer is full for
    #   0.2 s we give up for now; each watcher then tries again next time,
    #   so no event is lost.


class ProcessWatcher(Watcher):
    """Finds NEW processes by comparing process lists (snapshot diff).
    Checks often when things happen, rarely when it is calm (adaptive)."""

    def __init__(self, buffer, sysapi, fast_ms=50, slow_ms=500, calm_after=5.0):
        super().__init__("process watcher", buffer, sysapi, slow_ms / 1000)
        self.fast = fast_ms / 1000
        self.slow = slow_ms / 1000
        self.calm_after = calm_after
        self.known = set()
        self.last_new = 0.0
    # ^ known = the PIDs we have already seen. If fast == slow, the watcher
    #   simply checks at a fixed speed (used in the experiments).

    def setup(self):
        self.known = set(self.sys.list_processes())
    # ^ The baseline: processes that were already running when the exam
    #   started are never touched (they might hold someone's unsaved work).

    def check(self):
        processes = self.sys.list_processes()
        found_new = False
        for pid, (ppid, name) in processes.items():
            if pid in self.known:
                continue
            found_new = True
            parent_name = processes.get(ppid, (0, ""))[1]
            event = {"type": "process", "pid": pid, "ppid": ppid, "name": name,
                     "parent_name": parent_name}
            if self.send(event):
                self.known.add(pid)
        # ^ A PID that we have not seen before is a new process. It is only
        #   marked as known after the event was really put into the buffer.
        self.known.intersection_update(processes)
        # ^ Forget PIDs that are gone; Windows may give the same PID to a new
        #   process later.
        if found_new:
            self.last_new = time.monotonic()
        calm = time.monotonic() - self.last_new > self.calm_after
        self.interval = self.slow if calm else self.fast
        # ^ The optimization: after a new process we check every 50 ms
        #   (a student who opens one app often opens more); after 5 calm
        #   seconds we check only every 500 ms, which costs 10 times less CPU.


class UsbWatcher(Watcher):
    """Finds removable drives (USB sticks). Drives already plugged in at the
    start count as new too, so they are handled at once. A stick that is still
    there is sent again (at most 5 tries, 2 s apart), because Windows may still
    be busy with a new stick and refuse the first eject."""

    def __init__(self, buffer, sysapi, interval=0.5, tries=5, retry_after=2.0):
        super().__init__("usb watcher", buffer, sysapi, interval)
        self.tries = tries
        self.retry_after = retry_after
        self.known = {}
    # ^ known = {drive: (tries sent so far, when the last try was sent)}.

    def setup(self):
        self.known = {}

    def check(self):
        drives = self.sys.removable_drives()
        now = time.monotonic()
        for drive in sorted(drives):
            sent, last = self.known.get(drive, (0, 0.0))
            if sent >= self.tries or (sent and now - last < self.retry_after):
                continue
            event = {"type": "usb", "name": drive, "try": sent + 1,
                     "last_try": sent + 1 == self.tries}
            if self.send(event):
                self.known[drive] = (sent + 1, now)
        # ^ A drive letter that was not there before = a stick was plugged in:
        #   try 1. If the stick is still there 2 s later (the eject did not
        #   work, for example because Windows was still scanning it), it is
        #   sent again as try 2, and so on, at most 5 times (about 8 s).
        for drive in list(self.known):
            if drive not in drives:
                del self.known[drive]
    # ^ When the drive is gone (ejected or pulled out) we forget it, so it is
    #   reported again (from try 1) if it comes back.


class ClipboardWatcher(Watcher):
    """Notices every copy (Ctrl+C) through the clipboard sequence number."""

    def __init__(self, buffer, sysapi, interval=0.25):
        super().__init__("clipboard watcher", buffer, sysapi, interval)
        self.last = 0

    def setup(self):
        self.last = self.sys.clipboard_sequence()

    def check(self):
        number = self.sys.clipboard_sequence()
        if number == self.last:
            return
        if not self.sys.clipboard_has_data():
            self.last = number
        elif self.send({"type": "clipboard", "name": "", "seq": number}):
            self.last = number
    # ^ The number changes on every copy. When we empty the clipboard
    #   ourselves the number changes too, but then the clipboard has no data,
    #   so we ignore it. Without this check we would loop forever:
    #   empty -> change -> empty -> change ...
