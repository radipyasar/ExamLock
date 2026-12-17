"""The console version of the lockdown (Day 2): start an exam, print every action,
stop it with the teacher password (Ctrl+C), then print the report."""
import argparse
import getpass
import time

import config
from core import system
from core.engine import ExamEngine
from core.sync import SingleInstance


def show(entry):
    """Print one log entry (called by the logger thread)."""
    clock = time.strftime("%H:%M:%S", time.localtime(entry["time"]))
    ms = entry["reaction_ms"]
    extra = f"   [{ms:.0f} ms]" if ms is not None else ""
    print(f"{clock}  {entry['kind'].upper():<9} {entry['name']:<20} "
          f"{entry['detail']}{extra}", flush=True)


def print_report(r):
    def ms(value):
        return "-" if value is None else f"{value:.0f} ms"

    print("\n------------------------------ report ------------------------------")
    print(f"Blocked apps:     {r['blocked']}   (reaction: average "
          f"{ms(r['reaction_avg'])}, fastest {ms(r['reaction_min'])}, "
          f"slowest {ms(r['reaction_max'])})")
    print(f"Allowed new apps: {r['allowed']}   (allowed by the teacher: "
          f"{r['allowed_by_teacher']})")
    print(f"USB drives:       {r['usb']}      Copies: {r['clipboard']}      "
          f"Could not stop: {r['failed']}")
    for b in (r["events"], r["logs"]):
        print(f"Buffer '{b['name']}': {b['size']} slots, at most {b['high_water']} "
              f"used, {b['total']} items, full {b['full_timeouts']} times")
    print(f"Log: {r['written']} entries written in {r['commits']} commits")
    print(f"Process checks: {r['checks']} in {r['minutes'] * 60:.0f} s "
          f"(busy {r['busy_s'] * 1000:.0f} ms in total)")


def main():
    parser = argparse.ArgumentParser(description="Lab Exam Lockdown (console)")
    parser.add_argument("--seconds", type=float, default=0,
                        help="stop by itself after this many seconds (for tests)")
    args = parser.parse_args()
    # ^ python run_exam.py --seconds 30  runs for 30 s and then stops alone.

    instance = SingleInstance("LabExamLockdown")
    if not instance.ok:
        print("Lab Exam Lockdown is already running.")
        return
    # ^ The named mutex: only one lockdown at a time.

    settings = config.load()
    engine = ExamEngine(settings, on_entry=show)
    print("Administrator:", "yes" if system.is_admin() else
          "no (needed to eject USB drives and to stop admin programs)")
    engine.start()
    print("Exam running. Press Ctrl+C to stop (the teacher password is needed).\n")
    end = time.monotonic() + args.seconds if args.seconds else None
    try:
        while True:
            try:
                time.sleep(0.2)
                if end and time.monotonic() >= end:
                    break
            except KeyboardInterrupt:
                try:
                    password = getpass.getpass("\nTeacher password to stop: ")
                except (KeyboardInterrupt, EOFError):
                    password = ""
                if config.check_password(settings, password):
                    break
                print("Wrong password. The exam goes on.")
        # ^ The main thread only waits. Ctrl+C asks for the password; a
        #   wrong one (or another Ctrl+C) lets the exam go on.
    finally:
        engine.stop()
        # ^ 'finally' runs even after an unexpected error, so the threads
        #   always stop and no app is ever left frozen.
    print_report(engine.report())


if __name__ == "__main__":
    main()
