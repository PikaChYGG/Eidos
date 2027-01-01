"""Shared state for microphone and speech playback."""
from contextlib import contextmanager
from threading import Event, Lock

speaking = Event()
_lock = Lock()
_generation = 0

def generation():
    with _lock:
        return _generation

@contextmanager
def playback():
    global _generation
    with _lock:
        _generation += 1
        speaking.set()
    try:
        yield
    finally:
        speaking.clear()
