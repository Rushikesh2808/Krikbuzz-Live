import time
import math
from collections import deque

class SlidingWindowLimiter:
    def __init__(self, limit=5, window=10):
        self.limit = limit
        self.window = window
        self.requests = {}
        self.last_cleanup = 0

    def check(self, key, now=None):
        now = time.monotonic() if now is None else now

        if now - self.last_cleanup >= 60:
            for old_key, entries in list(self.requests.items()):
                if not entries or now - entries[-1] >= self.window:
                    del self.requests[old_key]
            self.last_cleanup = now

        timestamps = self.requests.setdefault(key, deque())

        while timestamps and now - timestamps[0] >= self.window:
            timestamps.popleft()

        if len(timestamps) >= self.limit:
            return max(1, math.ceil(self.window - (now - timestamps[0])))

        timestamps.append(now)
        return 0

chat_limiter = SlidingWindowLimiter(limit=5, window=10)