"""Bounded microphone capture and overlapping wake-word windows."""
from collections import deque
from queue import Empty, Full, Queue
import logging
import numpy as np
import sounddevice as sd
from speech_state import speaking, generation

log = logging.getLogger(__name__)

class BufferedMicrophone:
    def __init__(self, device, sample_rate, chunk_seconds, stop_event):
        self.frames = int(sample_rate * chunk_seconds)
        self.stop_event = stop_event
        # 60 seconds of buffering: Whisper inference may briefly run slower than capture.
        self.queue = Queue(maxsize=240)
        self.epoch = generation()
        self.dropped = 0
        self.stream = sd.InputStream(device=device, samplerate=sample_rate,
            channels=1, dtype="float32", blocksize=self.frames, callback=self._callback)

    def _callback(self, data, frames, timing, status):
        if speaking.is_set():
            return
        if status:
            log.warning("PortAudio input status: %s", status)
        block = (generation(), data.copy())
        try:
            self.queue.put_nowait(block)
        except Full:
            try:
                self.queue.get_nowait()
            except Empty:
                pass
            self.dropped += 1
            try:
                self.queue.put_nowait(block)
            except Full:
                # The consumer is stalled; keep the newest audio and count loss.
                pass

    def discard(self):
        while True:
            try:
                self.queue.get_nowait()
            except Empty:
                break
        self.epoch = generation()

    def read(self, frames):
        if frames != self.frames:
            raise ValueError("Unexpected microphone block size")
        while not self.stop_event.is_set():
            if speaking.is_set():
                self.discard()
                self.stop_event.wait(0.05)
                continue
            if self.epoch != generation():
                self.epoch = generation()
            try:
                epoch, block = self.queue.get(timeout=0.1)
            except Empty:
                continue
            if speaking.is_set() or epoch != generation():
                continue
            self.epoch = epoch
            overflow = self.dropped > 0
            if overflow:
                log.warning("Microphone buffer dropped %s blocks (queue capacity=%s)",
                            self.dropped, self.queue.maxsize)
                self.dropped = 0
            return block, overflow
        return np.zeros((frames, 1), dtype=np.float32), False

    def __enter__(self):
        self.stream.start()
        return self

    def __exit__(self, *exc):
        self.stream.stop()
        self.stream.close()

class WakeWindow:
    def __init__(self, window_blocks=12, hop_blocks=4, minimum_blocks=4, threshold=0.001):
        self.blocks = deque(maxlen=window_blocks)
        self.hop = hop_blocks
        self.minimum = minimum_blocks
        self.threshold = threshold
        self.since_check = 0

    def clear(self):
        self.blocks.clear()
        self.since_check = 0

    def push(self, block):
        self.blocks.append(block)
        self.since_check += 1
        if len(self.blocks) < self.minimum or self.since_check < self.hop:
            return None
        self.since_check = 0
        # Ignore silence and background noise below the existing speech threshold.
        if not any(float(np.sqrt(np.mean(b * b))) >= self.threshold for b in self.blocks if b.size):
            return None
        return np.concatenate(self.blocks)
