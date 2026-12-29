import asyncio
from contextvars import ContextVar


class Progress:
    """Retain updates for clients that subscribe after inference has started."""
    def __init__(self):
        self.events = []
        self.changed = asyncio.Event()
        self.task = None
        self.cancelled = False

    def emit(self, kind, **data):
        self.events.append({"type": kind, **data})
        self.changed.set()
        self.changed = asyncio.Event()


current = ContextVar("progress", default=None)


def publish(kind, **data):
    progress = current.get()
    if progress:
        progress.emit(kind, **data)
