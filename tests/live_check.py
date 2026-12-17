"""LIVE check with a REAL process: runs the real lockdown for a few seconds,
starts a test app, and checks that it is frozen and closed.
Run it yourself:  python tests/live_check.py --yes"""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from core.engine import ExamEngine  # noqa: E402

if os.name == "nt":
    TARGET, NAME = ["charmap.exe"], "charmap.exe"
else:
    TARGET, NAME = ["sleep", "30"], "sleep"
# ^ The test app: Character Map on Windows (a small, harmless Windows tool),
#   'sleep 30' on Linux. Nothing else is put in the blocked list.


def main():
    if "--yes" not in sys.argv:
        print("This runs the REAL lockdown for about 6 seconds. Save your work, then")
        print("run:  python tests/live_check.py --yes")
        return
    settings = config.load()
    settings.update(blocked=[NAME], block_unknown=False, block_usb=False,
                    block_clipboard=False, close_blocked=True)
    # ^ Only the test app is in the blocked list, unknown apps are NOT blocked,
    #   and USB and clipboard blocking are off: nothing else on your computer
    #   can be touched.
    entries = []
    db = os.path.join(tempfile.mkdtemp(), "live.db")
    engine = ExamEngine(settings, db_path=db, on_entry=entries.append)
    engine.start()
    time.sleep(1.0)
    print("Starting the test app:", " ".join(TARGET))
    app = subprocess.Popen(TARGET)
    end = time.monotonic() + 5
    while app.poll() is None and time.monotonic() < end:
        time.sleep(0.05)
    closed = app.poll() is not None
    if not closed:
        app.kill()
    engine.stop()
    # ^ Wait up to 5 s for the lockdown to close the test app.

    blocked = [e for e in entries if e["kind"] == "blocked" and e["name"] == NAME]
    print("\nLog of this check:")
    for e in entries:
        ms = f"  [{e['reaction_ms']:.0f} ms]" if e["reaction_ms"] is not None else ""
        print(f"  {e['kind']:<9} {e['name']:<14} {e['detail']}{ms}")
    if closed and blocked:
        print(f"\nPASS: {NAME} was frozen and closed "
              f"{blocked[0]['reaction_ms']:.0f} ms after it started.")
    else:
        print(f"\nFAIL: closed={closed}, blocked entries={len(blocked)}. "
              "See docs/ERRORS.md.")
        sys.exit(1)


if __name__ == "__main__":
    main()
