import asyncio

class Subscriber:
    def __init__(self):
        self.queue = asyncio.Queue(maxsize=1000)
        self.overflow = False

class ConnectionHub:
    def __init__(self):
        self.rooms: dict[str, set[Subscriber]] = {}

    def subscribe(self, match_id: str):
        subscriber = Subscriber()
        self.rooms.setdefault(match_id, set()).add(subscriber)
        return subscriber

    def unsubscribe(self, match_id: str, subscriber: Subscriber):
        room = self.rooms.get(match_id)
        if room is not None:
            room.discard(subscriber)
            if not room:
                self.rooms.pop(match_id, None)

    def has_viewers(self, match_id: str):
        return bool(self.rooms.get(match_id))

    def broadcast(self, match_id: str, event: dict):
        for subscriber in list(self.rooms.get(match_id, set())):
            try:
                subscriber.queue.put_nowait(event)
            except asyncio.QueueFull:
                subscriber.overflow = True
                self.unsubscribe(match_id, subscriber)
                while not subscriber.queue.empty():
                    subscriber.queue.get_nowait()
                subscriber.queue.put_nowait(None)

hub = ConnectionHub()