"""Synchronization tools made from OS objects: semaphore, reader-writer locks,
lock order (deadlock prevention) and the one-copy-only lock."""
import contextlib
import ctypes
import errno
import os
import tempfile
import threading
import time

from core import oscalls as osc


def _os_error():
    """Build an error from the last Windows error code or the last errno."""
    if osc.IS_WINDOWS:
        return ctypes.WinError(ctypes.get_last_error())
    code = ctypes.get_errno()
    return OSError(code, os.strerror(code))
# ^ When a system call fails we raise a normal Python error that contains
#   the OS's own error code and message.


# ------------------------------------------------------------------ lock order
_held = threading.local()
# ^ Every thread gets its own private list here: the locks it holds now.


def _order_take(rank, name):
    """Before taking a lock: stop if a lock with the same or a higher rank is held."""
    if rank is None:
        return
    held = getattr(_held, "locks", None)
    if held is None:
        held = _held.locks = []
    if held:
        top_rank, top_name = max(held)
        if rank <= top_rank:
            raise RuntimeError(
                f"Lock order broken: '{name}' (rank {rank}) was taken while "
                f"holding '{top_name}' (rank {top_rank}). This could deadlock.")
    held.append((rank, name))
# ^ Deadlock prevention: every lock has a rank and a thread may only take
#   locks in rising rank order. Then two threads can never wait for each
#   other in a circle (no circular wait = no deadlock). Breaking the order
#   is a bug, so we stop at once with a clear message.


def _order_release(rank):
    """After releasing a lock: remove it from this thread's list."""
    if rank is None:
        return
    held = _held.locks
    for i in range(len(held) - 1, -1, -1):
        if held[i][0] == rank:
            del held[i]
            return


class RankedLock:
    """A normal lock (mutex) with a rank. Use it with 'with'."""

    def __init__(self, rank, name):
        self.lock = threading.Lock()
        self.rank = rank
        self.name = name

    def __enter__(self):
        _order_take(self.rank, self.name)
        self.lock.acquire()
        return self

    def __exit__(self, *error):
        self.lock.release()
        _order_release(self.rank)
# ^ 'with stats_lock:' checks the order, takes the lock, runs the block and
#   always releases the lock at the end, even if the block raised an error.


# ------------------------------------------------------------------ semaphore
class Semaphore:
    """A counting semaphore made by the OS: a kernel object on Windows,
    a POSIX sem_t on Linux. wait() = P (down), signal() = V (up)."""

    def __init__(self, initial, maximum):
        self.maximum = maximum
        if osc.IS_WINDOWS:
            self.handle = osc.CreateSemaphoreW(None, initial, maximum, None)
            if not self.handle:
                raise _os_error()
        # ^ Windows: the kernel creates the semaphore and gives us a HANDLE.
        #   initial = the starting count, maximum = the highest count allowed.
        else:
            self.sem = osc.sem_t()
            if osc.sem_init(ctypes.byref(self.sem), 0, initial) != 0:
                raise _os_error()
        # ^ Linux: the semaphore lives in our memory (self.sem). The 0 means
        #   "shared by the threads of this process only".

    def wait(self, timeout=None):
        """Take one unit. Sleep while the count is 0. False if the timeout ran out."""
        if osc.IS_WINDOWS:
            ms = osc.INFINITE if timeout is None else max(0, int(timeout * 1000))
            result = osc.WaitForSingleObject(self.handle, ms)
            if result == osc.WAIT_OBJECT_0:
                return True
            if result == osc.WAIT_TIMEOUT:
                return False
            raise _os_error()
        # ^ WaitForSingleObject returns at once if the count is above 0 (and
        #   takes one). Otherwise the kernel puts the thread to sleep until
        #   another thread calls signal(), or until the time is up.
        #   ctypes lets other Python threads run while this one sleeps.
        if timeout is None:
            while osc.sem_wait(ctypes.byref(self.sem)) != 0:
                if ctypes.get_errno() != errno.EINTR:
                    raise _os_error()
            return True
        # ^ Linux, no timeout: sem_wait sleeps until the count is above 0.
        #   EINTR means a signal woke us up early, so we simply wait again.
        deadline = time.time() + timeout
        when = osc.timespec(int(deadline), int((deadline % 1) * 1_000_000_000))
        while osc.sem_timedwait(ctypes.byref(self.sem), ctypes.byref(when)) != 0:
            code = ctypes.get_errno()
            if code == errno.ETIMEDOUT:
                return False
            if code != errno.EINTR:
                raise _os_error()
        return True
        # ^ Linux, with a timeout: sem_timedwait wants the clock time at which
        #   to give up (now + timeout), as seconds plus nanoseconds.

    def signal(self):
        """Give one unit back. If a thread is sleeping in wait(), it wakes up."""
        if osc.IS_WINDOWS:
            if not osc.ReleaseSemaphore(self.handle, 1, None):
                raise _os_error()
        elif osc.sem_post(ctypes.byref(self.sem)) != 0:
            raise _os_error()
    # ^ ReleaseSemaphore / sem_post add 1 to the count and wake one sleeper.

    def close(self):
        """Give the semaphore back to the OS."""
        if osc.IS_WINDOWS:
            if self.handle:
                osc.CloseHandle(self.handle)
                self.handle = None
        else:
            osc.sem_destroy(ctypes.byref(self.sem))


# ------------------------------------------------------------ reader-writer locks
class _ReaderWriterBase:
    """Shared part of both reader-writer locks: the 'with' helpers."""

    @contextlib.contextmanager
    def read_lock(self):
        """with lock.read_lock(): ...  (many readers may be inside together)"""
        _order_take(self.rank, self.name)
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()
            _order_release(self.rank)

    @contextlib.contextmanager
    def write_lock(self):
        """with lock.write_lock(): ...  (one writer, and no readers, inside)"""
        _order_take(self.rank, self.name)
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()
            _order_release(self.rank)
# ^ A reader-writer lock lets many threads READ the shared data at the same
#   time, but a thread that WRITES must be alone. The 'with' form makes sure
#   the lock is always released, even when the code inside raises an error.


class OsRWLock(_ReaderWriterBase):
    """The reader-writer lock the OS gives us: SRWLOCK (Windows) or
    pthread_rwlock (Linux). The OS decides who goes first."""

    def __init__(self, rank=None, name="os rw lock"):
        self.rank = rank
        self.name = name
        if osc.IS_WINDOWS:
            self.lock = ctypes.c_void_p()
            osc.InitializeSRWLock(ctypes.byref(self.lock))
        # ^ An SRWLOCK is just one pointer-sized value in our memory.
        else:
            self.lock = osc.pthread_rwlock_t()
            if osc.pthread_rwlock_init(ctypes.byref(self.lock), None) != 0:
                raise _os_error()
        # ^ The POSIX lock is 56 bytes in our memory; None = default settings.

    def acquire_read(self):
        if osc.IS_WINDOWS:
            osc.AcquireSRWLockShared(ctypes.byref(self.lock))
        else:
            osc.pthread_rwlock_rdlock(ctypes.byref(self.lock))

    def release_read(self):
        if osc.IS_WINDOWS:
            osc.ReleaseSRWLockShared(ctypes.byref(self.lock))
        else:
            osc.pthread_rwlock_unlock(ctypes.byref(self.lock))

    def acquire_write(self):
        if osc.IS_WINDOWS:
            osc.AcquireSRWLockExclusive(ctypes.byref(self.lock))
        else:
            osc.pthread_rwlock_wrlock(ctypes.byref(self.lock))

    def release_write(self):
        if osc.IS_WINDOWS:
            osc.ReleaseSRWLockExclusive(ctypes.byref(self.lock))
        else:
            osc.pthread_rwlock_unlock(ctypes.byref(self.lock))
    # ^ "Shared" = reader, "exclusive" = writer. Each call goes straight to
    #   the OS. Windows promises no order between readers and writers; the
    #   default Linux lock lets new readers in first, so a writer can starve.


class WriterPriorityRWLock(_ReaderWriterBase):
    """The textbook readers-writers solution with WRITER priority, built from
    four of our OS semaphores. A waiting writer stops new readers."""

    def __init__(self, rank=None, name="writer-priority rw lock"):
        self.rank = rank
        self.name = name
        self.read_try = Semaphore(1, 1)
        self.resource = Semaphore(1, 1)
        self.read_count_lock = Semaphore(1, 1)
        self.write_count_lock = Semaphore(1, 1)
        self.read_count = 0
        self.write_count = 0
    # ^ read_try: the door every reader must pass; the first waiting writer
    #   closes it. resource: the shared data itself. The two *_count_lock
    #   semaphores protect the counters read_count and write_count.

    def acquire_read(self):
        self.read_try.wait()
        self.read_count_lock.wait()
        self.read_count += 1
        if self.read_count == 1:
            self.resource.wait()
        self.read_count_lock.signal()
        self.read_try.signal()
    # ^ A reader passes the door (it waits here if a writer is waiting).
    #   The FIRST reader locks the data against writers; later readers just
    #   add 1 to the count and walk in.

    def release_read(self):
        self.read_count_lock.wait()
        self.read_count -= 1
        if self.read_count == 0:
            self.resource.signal()
        self.read_count_lock.signal()
    # ^ The LAST reader to leave unlocks the data, so a writer can enter.
    #   Note: this may be a different thread from the one that locked it.
    #   A semaphore allows that; a mutex would not (a mutex has an owner).

    def acquire_write(self):
        self.write_count_lock.wait()
        self.write_count += 1
        if self.write_count == 1:
            self.read_try.wait()
        self.write_count_lock.signal()
        self.resource.wait()
    # ^ The FIRST waiting writer closes the door, so no NEW reader can enter.
    #   Then it waits until the readers already inside have left.

    def release_write(self):
        self.resource.signal()
        self.write_count_lock.wait()
        self.write_count -= 1
        if self.write_count == 0:
            self.read_try.signal()
        self.write_count_lock.signal()
    # ^ The writer unlocks the data. The LAST writer opens the door again,
    #   so the waiting readers can continue.


# ------------------------------------------------------------- one copy only
class SingleInstance:
    """Only one copy of the app may run: a named kernel mutex on Windows,
    a locked file on Linux. Check .ok after creating it."""

    def __init__(self, name):
        self.ok = True
        if osc.IS_WINDOWS:
            ctypes.set_last_error(0)
            self.handle = osc.CreateMutexW(None, False, "Local\\" + name)
            if not self.handle:
                raise _os_error()
            if ctypes.get_last_error() == osc.ERROR_ALREADY_EXISTS:
                self.ok = False
        # ^ Windows: a mutex WITH A NAME can be seen by every process of this
        #   user session. If it already exists, another copy is running.
        #   We keep the handle open; Windows closes it when the app ends.
        else:
            import fcntl
            path = os.path.join(tempfile.gettempdir(), name + ".lock")
            self.file = open(path, "w")
            try:
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                self.ok = False
        # ^ Linux: lock a file without waiting (LOCK_NB). If another process
        #   holds the lock, flock fails at once and we know a copy is running.

    def close(self):
        """Let another copy start (the OS also does this when the app ends)."""
        if osc.IS_WINDOWS:
            osc.CloseHandle(self.handle)
        else:
            self.file.close()
