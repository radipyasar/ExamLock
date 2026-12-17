"""The exam rules, shared by many threads and guarded by a readers-writers lock.
Readers: the enforcer (for every event) and the window. Writer: the teacher."""
from core import policy
from core.sync import OsRWLock, WriterPriorityRWLock

RULES_RANK = 1
# ^ The lock order of the whole app: rules (1), then the frozen list (2),
#   then the stats (3). A thread may only take locks in this order.


class ExamRules:
    """The allowed list, the blocked list and the options of the exam."""

    def __init__(self, settings, use_os_lock=False):
        if use_os_lock:
            self.lock = OsRWLock(RULES_RANK, "rules")
        else:
            self.lock = WriterPriorityRWLock(RULES_RANK, "rules")
        # ^ Normally the textbook writer-priority lock, so a teacher's change
        #   is never kept waiting by the constant stream of readers.
        self.changes = 0
        self.load(settings)

    def load(self, settings):
        """WRITER: take new lists and options from the settings."""
        with self.lock.write_lock():
            self.allowed = {n.strip().lower() for n in settings["allowed"] if n.strip()}
            self.blocked = {n.strip().lower() for n in settings["blocked"] if n.strip()}
            self.allow_children = settings["allow_children"]
            self.block_unknown = settings["block_unknown"]
            self.close_blocked = settings["close_blocked"]
            self.block_usb = settings["block_usb"]
            self.block_clipboard = settings["block_clipboard"]
            self.changes += 1
    # ^ Everything is replaced while the writer is alone, so no reader can
    #   ever see half-old, half-new rules.

    def decide(self, proc):
        """READER: judge one new process with the current rules."""
        with self.lock.read_lock():
            return policy.decide(proc, self.allowed, self.blocked, self.allow_children,
                                 self.block_unknown)

    def option(self, name):
        """READER: the current value of one option, e.g. option('block_usb')."""
        with self.lock.read_lock():
            return getattr(self, name)

    def snapshot(self):
        """READER: a copy of the rules (for the window and the report)."""
        with self.lock.read_lock():
            return {"allowed": sorted(self.allowed), "blocked": sorted(self.blocked),
                    "allow_children": self.allow_children,
                    "block_unknown": self.block_unknown,
                    "close_blocked": self.close_blocked,
                    "block_usb": self.block_usb,
                    "block_clipboard": self.block_clipboard, "changes": self.changes}
    # ^ Many readers can do these at the same time. They only wait while
    #   the teacher (a writer) is changing the rules.
