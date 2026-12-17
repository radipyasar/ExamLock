"""Day 1 experiments. E1: busy waiting vs a semaphore.
E2: how long a writer waits in the OS reader-writer lock vs the writer-priority lock."""
import collections
import os
import platform
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# ^ Lets this tool find the 'core' package when run from the project folder.

from core.bounded_buffer import STOP, BoundedBuffer  # noqa: E402
from core.sync import OsRWLock, WriterPriorityRWLock  # noqa: E402

ITEMS = 100
GAP = 0.02
# ^ E1: the producer makes 100 items, one every 20 ms (about 2 seconds).


def produce(put):
    """Make ITEMS items; each item is the time it was made. Then send STOP."""
    for _ in range(ITEMS):
        time.sleep(GAP)
        put(time.perf_counter())
    put(STOP)


def busy_wait_run():
    """The consumer checks the queue again and again without ever sleeping."""
    queue = collections.deque()
    delays = []
    result = {}

    def consumer():
        while True:
            if queue:
                item = queue.popleft()
                if item == STOP:
                    break
                delays.append(time.perf_counter() - item)
        result["cpu"] = time.thread_time()
    # ^ This is BUSY WAITING: when the queue is empty, the loop simply runs
    #   again at once. It never sleeps, so it burns CPU all the time.
    #   time.thread_time() = the CPU time this one thread has used.

    t = threading.Thread(target=consumer)
    t.start()
    start = time.perf_counter()
    produce(queue.append)
    t.join()
    return result["cpu"], time.perf_counter() - start, delays


def semaphore_run():
    """The consumer sleeps inside the semaphore until an item arrives."""
    buffer = BoundedBuffer(16, "e1")
    delays = []
    result = {}

    def consumer():
        while True:
            item = buffer.get()
            if item == STOP:
                break
            delays.append(time.perf_counter() - item)
        result["cpu"] = time.thread_time()
    # ^ buffer.get() waits on the 'full' semaphore. The OS puts the thread to
    #   sleep and wakes it only when the producer calls signal().

    t = threading.Thread(target=consumer)
    t.start()
    start = time.perf_counter()
    produce(buffer.put)
    t.join()
    return result["cpu"], time.perf_counter() - start, delays


def writer_wait(lock, seconds=3.0, readers=6):
    """Readers read without a break; one writer tries to write every 50 ms."""
    stop = time.monotonic() + seconds
    waits = []
    reads = []

    def reader():
        done = 0
        while time.monotonic() < stop:
            with lock.read_lock():
                time.sleep(0.002)
            done += 1
        reads.append(done)
    # ^ Each reader holds the read lock for 2 ms, again and again. With 6 of
    #   them there is almost always at least one reader inside.

    def writer():
        while time.monotonic() < stop:
            start = time.perf_counter()
            with lock.write_lock():
                waits.append(time.perf_counter() - start)
                time.sleep(0.001)
            time.sleep(0.05)
    # ^ The writer measures how long it waited before it got in.

    threads = [threading.Thread(target=reader) for _ in range(readers)]
    threads.append(threading.Thread(target=writer))
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return waits, sum(reads)


def main():
    lines = [f"Lab Exam Lockdown - Day 1 experiments ({platform.system()} "
             f"{platform.release()}, Python {platform.python_version()})", ""]

    lines.append("E1: waiting for work, busy waiting vs semaphore "
                 f"({ITEMS} items, one every {GAP * 1000:.0f} ms)")
    for label, run in (("busy waiting", busy_wait_run), ("semaphore", semaphore_run)):
        cpu, wall, delays = run()
        lines.append(f"  {label:<13} CPU used {cpu:6.2f} s of {wall:4.2f} s "
                     f"({cpu / wall * 100:5.1f} %)   average delay "
                     f"{statistics.mean(delays) * 1000:6.2f} ms")
    # ^ CPU % = how much of one CPU core the waiting consumer used.
    #   Delay = time from "item made" to "item taken" (how fast it reacts).

    lines += ["", "E2: writer wait with 6 busy readers (3 seconds each)"]
    for label, lock in (("OS lock", OsRWLock()),
                        ("writer-priority", WriterPriorityRWLock())):
        waits, reads = writer_wait(lock)
        lines.append(f"  {label:<16} writes {len(waits):3d}   average wait "
                     f"{statistics.mean(waits) * 1000:7.1f} ms   longest wait "
                     f"{max(waits) * 1000:7.1f} ms   reads {reads}")
    # ^ Fewer writes and long waits mean the writer was starved by readers.

    text = "\n".join(lines)
    print(text)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "bench_sync.txt"), "w") as f:
        f.write(text + "\n")
    print("\nSaved in results/bench_sync.txt (use these numbers in the report).")
    # ^ The results are saved, so you can copy them into your report later.


if __name__ == "__main__":
    main()
