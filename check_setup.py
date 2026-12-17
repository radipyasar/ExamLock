"""Day 1: checks Python, PySide6 and every system call the project will use."""
import os
import platform
import shutil
import sqlite3
import struct
import sys


def line(ok, text):
    print(("  OK    " if ok else "  FAIL  ") + text)
    return ok


def main():
    print("Lab Exam Lockdown - setup check\n")
    good = line(sys.version_info >= (3, 12),
                f"Python {platform.python_version()} ({struct.calcsize('P') * 8}-bit)")
    # ^ struct.calcsize('P') = the size of a pointer: 8 bytes = 64-bit Python.
    in_venv = sys.prefix != sys.base_prefix
    good &= line(in_venv, "inside the virtual environment (.venv)" if in_venv else
                 "NOT inside .venv: run .venv\\Scripts\\Activate.ps1 first")
    good &= line(os.path.isdir("core"), "started from the project folder")

    try:
        import PySide6
        good &= line(True, f"PySide6 {PySide6.__version__} (for the window, Day 3)")
    except ImportError:
        good &= line(False, "PySide6 is missing: pip install -r requirements.txt")

    try:
        from core import oscalls
        found = [n for n, v in vars(oscalls).items()
                 if callable(v) and hasattr(v, "argtypes")]
        good &= line(True, f"{len(found)} system calls found in the OS libraries")
    except (OSError, AttributeError) as error:
        good &= line(False, f"a system call is missing: {error}")
    # ^ Importing core/oscalls.py looks up EVERY system call of the project in
    #   kernel32, user32, ntdll and shell32 (or libc). A wrong name fails here,
    #   on Day 1, instead of in the middle of an exam.

    try:
        from core.sync import OsRWLock, Semaphore
        s = Semaphore(0, 1)
        s.signal()
        ok = s.wait(timeout=1) and not s.wait(timeout=0.01)
        s.close()
        lock = OsRWLock()
        with lock.read_lock():
            pass
        with lock.write_lock():
            pass
        good &= line(ok, "OS semaphore and OS reader-writer lock work")
    except Exception as error:
        good &= line(False, f"synchronization test failed: {error}")
    # ^ One real round trip: signal() then wait() on a kernel semaphore, and
    #   one read lock and one write lock on the OS reader-writer lock.

    if os.name == "nt":
        from core import oscalls
        admin = bool(oscalls.IsUserAnAdmin())
    else:
        admin = os.geteuid() == 0
    print(f"  INFO  administrator: {'yes' if admin else 'no'} (needed later to eject "
          "USB drives)")
    print(f"  INFO  SQLite {sqlite3.sqlite_version}")
    print(f"  INFO  git: {'found' if shutil.which('git') else 'NOT found'}")
    print("\nAll good. You can continue." if good else
          "\nFix the FAIL lines first (see docs/ERRORS.md).")


if __name__ == "__main__":
    main()
