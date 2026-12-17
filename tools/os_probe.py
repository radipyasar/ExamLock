"""Day 2: tries every part of the OS layer (core/system.py) on this computer and
prints what the OS answers. With --freeze-test it also freezes, unfreezes and
closes a small test app, so you can SEE what NtSuspendProcess does."""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import system  # noqa: E402


def show(label, value):
    print(f"  {label:<28} {value}")


def main():
    print("The OS layer on this computer\n")
    start = time.perf_counter()
    processes = system.list_processes()
    took = (time.perf_counter() - start) * 1000
    show("processes running", f"{len(processes)} (snapshot took {took:.2f} ms)")
    names = sorted({name for _, name in processes.values()})
    show("some program names", ", ".join(names[:8]) + " ...")
    # ^ CreateToolhelp32Snapshot + Process32FirstW / Process32NextW.

    me = system.process_details(os.getpid())
    show("this Python's path", me["path"])
    show("started", time.strftime("%H:%M:%S", time.localtime(me["start"])) +
         f" ({time.time() - me['start']:.1f} s ago)")
    show("same session as us", me["same_session"])
    parent_pid, my_name = processes.get(os.getpid(), (0, "?"))
    show("my name / my parent", f"{my_name} / {processes.get(parent_pid, (0, '?'))[1]}")
    # ^ OpenProcess, QueryFullProcessImageNameW, GetProcessTimes and
    #   ProcessIdToSessionId, used on our own process.

    show("removable drives", sorted(system.removable_drives()) or "none")
    show("clipboard number", system.clipboard_sequence())
    show("clipboard has data", system.clipboard_has_data())
    show("administrator", system.is_admin())
    # ^ GetLogicalDrives + GetDriveTypeW, and the clipboard calls.

    if "--freeze-test" not in sys.argv:
        print("\nAdd --freeze-test to watch a test app being frozen and unfrozen.")
        return
    target = ["charmap.exe"] if os.name == "nt" else ["sleep", "60"]
    print(f"\nFreeze test with {target[0]}:")
    app = subprocess.Popen(target)
    time.sleep(2)
    print("  frozen:", system.freeze(app.pid),
          "-> for 5 s, try to click the app: it does not react")
    time.sleep(5)
    print("  unfrozen:", system.resume(app.pid), "-> now it reacts again")
    time.sleep(3)
    print("  closed:", system.kill(app.pid))
    app.wait()
    # ^ NtSuspendProcess stops every thread of the app; it cannot even redraw
    #   its window. NtResumeProcess lets it run again. TerminateProcess ends it.


if __name__ == "__main__":
    main()
