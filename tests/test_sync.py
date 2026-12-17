"""Tests for the semaphore, the bounded buffer, both reader-writer locks,
the lock order check and the one-copy-only lock."""
import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# ^ Lets this file find the 'core' package when it is run as
#   "python tests/test_sync.py" from the project folder.

from core.bounded_buffer import STOP, BoundedBuffer  # noqa: E402
from core.sync import (OsRWLock, RankedLock, Semaphore, SingleInstance,  # noqa: E402
                       WriterPriorityRWLock)


class SemaphoreTests(unittest.TestCase):

    def test_count_and_timeout(self):
        s = Semaphore(2, 5)
        self.assertTrue(s.wait())
        self.assertTrue(s.wait())
        self.assertFalse(s.wait(timeout=0.05))
        s.signal()
        self.assertTrue(s.wait(timeout=0.05))
        s.close()
    # ^ Count 2: two waits pass, the third times out (False). After one
    #   signal() there is one unit again.

    def test_signal_wakes_a_sleeping_thread(self):
        s = Semaphore(0, 1)
        woke = []

        def sleeper():
            start = time.perf_counter()
            s.wait()
            woke.append(time.perf_counter() - start)

        t = threading.Thread(target=sleeper)
        t.start()
        time.sleep(0.15)
        s.signal()
        t.join(2)
        self.assertEqual(len(woke), 1)
        self.assertGreater(woke[0], 0.1)
        s.close()
    # ^ The thread sleeps in wait() (count 0) until the main thread calls
    #   signal() about 0.15 s later.


class BoundedBufferTests(unittest.TestCase):

    def test_first_in_first_out(self):
        b = BoundedBuffer(4)
        for n in range(1, 4):
            b.put(n)
        self.assertEqual([b.get(), b.get(), b.get()], [1, 2, 3])
        self.assertIsNone(b.get(timeout=0.05))

    def test_full_buffer_times_out(self):
        b = BoundedBuffer(2)
        self.assertTrue(b.put("a"))
        self.assertTrue(b.put("b"))
        self.assertFalse(b.put("c", timeout=0.05))
        stats = b.stats()
        self.assertEqual(stats["full_timeouts"], 1)
        self.assertEqual(stats["high_water"], 2)
    # ^ With 2 slots, the third put cannot find a free slot and gives up.

    def test_many_producers_and_consumers(self):
        b = BoundedBuffer(8)
        received = []
        received_lock = threading.Lock()

        def producer(pid):
            for n in range(500):
                b.put((pid, n))

        def consumer():
            while True:
                item = b.get()
                if item == STOP:
                    return
                with received_lock:
                    received.append(item)

        consumers = [threading.Thread(target=consumer) for _ in range(3)]
        producers = [threading.Thread(target=producer, args=(p,)) for p in range(4)]
        for t in consumers + producers:
            t.start()
        for t in producers:
            t.join(20)
        for _ in consumers:
            b.put(STOP)
        for t in consumers:
            t.join(20)
        expected = {(p, n) for p in range(4) for n in range(500)}
        self.assertEqual(len(received), 2000)
        self.assertEqual(set(received), expected)
        self.assertLessEqual(b.stats()["high_water"], 8)
    # ^ 4 producers put 2000 items through only 8 slots while 3 consumers
    #   take them out. Every item must arrive exactly once: nothing lost,
    #   nothing doubled. That proves the semaphores and the mutex work.


class ReaderWriterTests(unittest.TestCase):

    def check_safety(self, lock):
        state = {"readers": 0, "writers": 0, "bad": 0}
        state_lock = threading.Lock()
        stop = time.monotonic() + 1.0

        def reader():
            while time.monotonic() < stop:
                with lock.read_lock():
                    with state_lock:
                        state["readers"] += 1
                        if state["writers"]:
                            state["bad"] += 1
                    time.sleep(0.001)
                    with state_lock:
                        state["readers"] -= 1

        def writer():
            while time.monotonic() < stop:
                with lock.write_lock():
                    with state_lock:
                        state["writers"] += 1
                        if state["readers"] or state["writers"] > 1:
                            state["bad"] += 1
                    time.sleep(0.002)
                    with state_lock:
                        state["writers"] -= 1
                time.sleep(0.005)

        threads = [threading.Thread(target=reader) for _ in range(5)]
        threads += [threading.Thread(target=writer) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
        self.assertEqual(state["bad"], 0)
    # ^ 5 readers and 2 writers run for 1 second. A writer must never be
    #   inside together with a reader or with another writer.

    def test_os_lock_is_safe(self):
        self.check_safety(OsRWLock())

    def test_writer_priority_lock_is_safe(self):
        self.check_safety(WriterPriorityRWLock())

    def test_writer_is_not_starved(self):
        lock = WriterPriorityRWLock()
        stop = time.monotonic() + 1.2

        def reader():
            while time.monotonic() < stop:
                with lock.read_lock():
                    time.sleep(0.005)

        readers = [threading.Thread(target=reader) for _ in range(4)]
        for t in readers:
            t.start()
        time.sleep(0.2)
        start = time.perf_counter()
        with lock.write_lock():
            waited = time.perf_counter() - start
        for t in readers:
            t.join(10)
        self.assertLess(waited, 0.5)
    # ^ 4 readers keep reading without a break. With writer priority, the
    #   writer only waits for the readers already inside (a few ms).


class LockOrderTests(unittest.TestCase):

    def test_rising_order_is_fine_and_falling_order_is_caught(self):
        rules = WriterPriorityRWLock(rank=1, name="rules")
        stats = RankedLock(3, "stats")
        with rules.read_lock():
            with stats:
                pass
        with stats:
            with self.assertRaises(RuntimeError):
                with rules.read_lock():
                    pass
        with rules.write_lock():
            with stats:
                pass
    # ^ rules (rank 1) then stats (rank 3) is allowed. stats then rules would
    #   be the opposite order, which could deadlock, so it raises at once.
    #   After the error, the correct order still works.


class SingleInstanceTests(unittest.TestCase):

    def test_second_copy_is_detected(self):
        first = SingleInstance("ExamLockTest%d" % os.getpid())
        second = SingleInstance("ExamLockTest%d" % os.getpid())
        self.assertTrue(first.ok)
        self.assertFalse(second.ok)
        second.close()
        first.close()
    # ^ The first lock works; the second one, with the same name, sees that
    #   a copy is already running.


if __name__ == "__main__":
    unittest.main(verbosity=2)
