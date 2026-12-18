"""Day 3 experiments with the real OS. E3: how often to check for new processes
(fixed fast, fixed slow, adaptive). E4: log writing (one commit per entry vs groups).
E5: what one check costs. Run: python tools/bench_engine.py"""
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import system  # noqa: E402
from core.bounded_buffer import STOP, BoundedBuffer  # noqa: E402
from core.enforcer import make_entry  # noqa: E402
from core.logger import Logger  # noqa: E402
from core.watchers import ProcessWatcher  # noqa: E402

CHILD = [sys.executable, "-c", "import time; time.sleep(2)"]
# ^ The test process: a Python that sleeps for 2 seconds and ends.


def polling_run(fast_ms, slow_ms, seconds):
    """Run one process watcher; start test processes in bursts; measure."""
    buffer = BoundedBuffer(64, "e3")
    watcher = ProcessWatcher(buffer, system, fast_ms, slow_ms, calm_after=3.0)
    seen, started, children = {}, {}, []
    stop = threading.Event()

    def consumer():
        while not stop.is_set():
            event = buffer.get(timeout=0.2)
            if event:
                seen[event["pid"]] = event["seen"]
    # ^ Remember WHEN the watcher saw each new process.

    def spawner():
        gap = 2.0
        while not stop.wait(gap):
            for _ in range(3):
                child = subprocess.Popen(CHILD)
                started[child.pid] = system.process_details(child.pid)["start"]
                children.append(child)
                time.sleep(0.3)
            gap = 10.0
    # ^ A burst of 3 new processes, 0.3 s apart, then 10 calm seconds, again
    #   and again (like a student who opens a few apps, then works). For each
    #   one we ask the OS when it was created.

    threads = [threading.Thread(target=consumer), threading.Thread(target=spawner)]
    watcher.start()
    for t in threads:
        t.start()
    time.sleep(seconds)
    stop.set()
    watcher.stop()
    watcher.join()
    for t in threads:
        t.join()
    for child in children:
        child.wait()
    delays = [(seen[pid] - start) * 1000 for pid, start in started.items()
              if pid in seen and start]
    return watcher, delays
    # ^ Delay = seen by the watcher - created by the OS, for our processes.


def logging_run(batch_size, entries=500):
    """Write `entries` log entries with a given group size and time it."""
    folder = tempfile.mkdtemp()
    buffer = BoundedBuffer(256, "e4")
    logger = Logger(buffer, os.path.join(folder, "bench.db"), "bench",
                    batch_size=batch_size)
    start = time.perf_counter()
    logger.start()
    for n in range(entries):
        buffer.put(make_entry("blocked", f"app{n}.exe", "benchmark", 10.0))
    buffer.put(STOP)
    logger.join()
    return time.perf_counter() - start, logger.commits
    # ^ The time includes the final writes, because we wait for the logger
    #   thread to end (STOP comes after every entry).


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 30
    lines = [f"Lab Exam Lockdown - Day 3 experiments ({platform.system()} "
             f"{platform.release()}, Python {platform.python_version()})", ""]

    lines.append(f"E3: checking for new processes ({seconds:.0f} s per row, bursts of "
                 "3 test processes)")
    for label, fast, slow in (("fixed 50 ms", 50, 50), ("fixed 500 ms", 500, 500),
                              ("adaptive 50/500", 50, 500)):
        watcher, delays = polling_run(fast, slow, seconds)
        busy = watcher.busy_time / seconds * 100
        lines.append(f"  {label:<16} checks {watcher.checks:5d}   CPU busy "
                     f"{busy:5.2f} %   delay average "
                     f"{statistics.mean(delays):6.0f} ms   longest "
                     f"{max(delays):6.0f} ms   (n={len(delays)})")
        print(lines[-1])
    # ^ CPU busy = time spent inside the checks / total time.
    #   Delay = how long a new process ran before we saw it.

    lines += ["", "E4: writing 500 log entries into SQLite"]
    for batch in (1, 50):
        took, commits = logging_run(batch)
        lines.append(f"  group size {batch:3d}   {took * 1000:8.0f} ms   commits "
                     f"{commits:4d}   {took / 500 * 1000:7.3f} ms per entry")
        print(lines[-1])

    lines += ["", "E5: the cost of one check"]
    runs = 100
    start = time.perf_counter()
    for _ in range(runs):
        processes = system.list_processes()
    list_ms = (time.perf_counter() - start) / runs * 1000
    start = time.perf_counter()
    for pid in processes:
        system.process_details(pid)
    details_ms = (time.perf_counter() - start) * 1000
    lines.append(f"  process list (snapshot) of {len(processes)} processes: "
                 f"{list_ms:.2f} ms")
    lines.append(f"  full details of ALL {len(processes)} processes: "
                 f"{details_ms:.1f} ms (we only do this for NEW processes)")
    # ^ The cheap snapshot runs at every check; the expensive details only
    #   for the few new PIDs. That is why the watcher is so light.

    text = "\n".join(lines)
    print("\n" + text)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "bench_engine.txt"), "w") as f:
        f.write(text + "\n")
    print("\nSaved in results/bench_engine.txt")


if __name__ == "__main__":
    main()
