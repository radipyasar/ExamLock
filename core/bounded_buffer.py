"""The bounded buffer (producer-consumer problem), built from three OS semaphores."""
from core.sync import Semaphore

STOP = "STOP"
# ^ A special item. When a consumer takes STOP out of the buffer, it finishes.


class BoundedBuffer:
    """A fixed number of slots shared by producer threads and consumer threads."""

    def __init__(self, size, name="buffer"):
        self.name = name
        self.size = size
        self.slots = [None] * size
        self.put_index = 0
        self.get_index = 0
        # ^ A ring: put_index is where the next item goes in, get_index is where
        #   the next item comes out. Both go round and round (0, 1, ... size-1, 0).
        self.empty = Semaphore(size, size)
        self.full = Semaphore(0, size)
        self.mutex = Semaphore(1, 1)
        # ^ The classic three semaphores:
        #   empty = number of FREE slots (starts at size),
        #   full  = number of FILLED slots (starts at 0),
        #   mutex = only one thread may change the slots at a time.
        self.count = 0
        self.high_water = 0
        self.total_put = 0
        self.full_timeouts = 0
        # ^ Numbers for the report: items inside now, the most items that were
        #   ever inside at once, all items so far, and how many times a
        #   producer found the buffer full and gave up waiting.

    def put(self, item, timeout=None):
        """Producer side. Wait for a free slot, then add the item.
        Returns False if no slot became free within the timeout."""
        if not self.empty.wait(timeout):
            self.mutex.wait()
            self.full_timeouts += 1
            self.mutex.signal()
            return False
        # ^ down(empty): take one free slot. If there is none, the producer
        #   SLEEPS here (no CPU used) until a consumer frees a slot.
        self.mutex.wait()
        self.slots[self.put_index] = item
        self.put_index = (self.put_index + 1) % self.size
        self.count += 1
        self.total_put += 1
        self.high_water = max(self.high_water, self.count)
        self.mutex.signal()
        # ^ The critical section: only one thread at a time changes the slots
        #   and the numbers, so two producers never write into the same slot.
        self.full.signal()
        return True
        # ^ up(full): one more filled slot. A sleeping consumer wakes up.

    def get(self, timeout=None):
        """Consumer side. Wait for a filled slot, then take the item out.
        Returns None if nothing arrived within the timeout."""
        if not self.full.wait(timeout):
            return None
        # ^ down(full): take one filled slot. If the buffer is empty, the
        #   consumer SLEEPS here until a producer adds something.
        self.mutex.wait()
        item = self.slots[self.get_index]
        self.slots[self.get_index] = None
        self.get_index = (self.get_index + 1) % self.size
        self.count -= 1
        self.mutex.signal()
        # ^ The critical section of the consumer: take the oldest item out
        #   (first in, first out).
        self.empty.signal()
        return item
        # ^ up(empty): one more free slot. A sleeping producer wakes up.

    def stats(self):
        """A copy of the buffer's numbers (taken safely under the mutex)."""
        self.mutex.wait()
        numbers = {"name": self.name, "size": self.size, "count": self.count,
                   "high_water": self.high_water, "total": self.total_put,
                   "full_timeouts": self.full_timeouts}
        self.mutex.signal()
        return numbers

    def close(self):
        """Give the three semaphores back to the OS."""
        for semaphore in (self.empty, self.full, self.mutex):
            semaphore.close()
