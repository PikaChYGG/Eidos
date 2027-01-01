"""Bounded microphone capture and overlapping wake-word windows."""
from collections import deque
from queue import Empty, Full, Queue
import logging
import threading

import numpy as np
import sounddevice as sd

from speech_state import speaking, generation

log = logging.getLogger(__name__)


class BufferedMicrophone:
    """Continuously capture microphone blocks without blocking PortAudio.

    The consumer can pause capture while running expensive inference. On resume,
    stale queued audio is discarded instead of being replayed as a delayed command.
    """

    def __init__(self, device, sample_rate, chunk_seconds, stop_event):
        self.frames = int(sample_rate * chunk_seconds)
        self.stop_event = stop_event
        self.queue = Queue(maxsize=48)  # 12 seconds at 250 ms per block
        self.epoch = generation()
        self.dropped = 0
        self.paused = threading.Event()
        self.stream = sd.InputStream(
            device=device,
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            blocksize=self.frames,
            callback=self._callback,
        )

    def _callback(self, data, frames, timing, status):
        # Keep the real-time callback short: never wait for the consumer.
        if self.paused.is_set() or speaking.is_set():
            return

        if status:
            log.warning("PortAudio input status: %s", status)

        block = (generation(), data.copy())

        # Recheck after copying because pause() may have been called meanwhile.
        if self.paused.is_set() or speaking.is_set():
            return

        try:
            self.queue.put_nowait(block)
        except Full:
            # Drop the oldest block so the consumer receives current audio,
            # not a long-delayed backlog.
            try:
                self.queue.get_nowait()
            except Empty:
                pass

            self.dropped += 1
            try:
                self.queue.put_nowait(block)
            except Full:
                self.dropped += 1

    def _clear_queue(self):
        while True:
            try:
                self.queue.get_nowait()
            except Empty:
                break

    def discard(self):
        self._clear_queue()
        self.epoch = generation()

    def pause(self):
        """Temporarily stop accepting audio while inference is running."""
        self.paused.set()
        self._clear_queue()
        if self.dropped:
            log.warning(
                "Microphone dropped %s blocks before pause (queue capacity=%s)",
                self.dropped,
                self.queue.maxsize,
            )
        self.dropped = 0
        self.epoch = generation()

    def resume(self):
        """Resume with a clean queue; never replay audio captured during inference."""
        self._clear_queue()
        self.dropped = 0
        self.epoch = generation()
        self.paused.clear()

    def read(self, frames):
        if frames != self.frames:
            raise ValueError("Unexpected microphone block size")

        while not self.stop_event.is_set():
            if self.paused.is_set() or speaking.is_set():
                self.discard()
                self.stop_event.wait(0.05)
                continue

            if self.epoch != generation():
                self.epoch = generation()

            try:
                epoch, block = self.queue.get(timeout=0.1)
            except Empty:
                continue

            if self.paused.is_set() or speaking.is_set() or epoch != generation():
                continue

            self.epoch = epoch
            overflow = self.dropped > 0
            if overflow:
                log.warning(
                    "Microphone buffer dropped %s blocks (queue capacity=%s)",
                    self.dropped,
                    self.queue.maxsize,
                )
                self.dropped = 0

            return block, overflow

        return np.zeros((frames, 1), dtype=np.float32), False

    def __enter__(self):
        self.stream.start()
        return self

    def __exit__(self, *exc):
        self.paused.set()
        self.stream.stop()
        self.stream.close()


class WakeWindow:
    """Build overlapping audio windows for wake-word recognition."""

    def __init__(
        self,
        window_blocks=12,
        hop_blocks=4,
        minimum_blocks=8,
        threshold=0.001,
    ):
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

        # Ignore windows that contain no block above the speech threshold.
        if not any(
            float(np.sqrt(np.mean(b * b))) >= self.threshold
            for b in self.blocks
            if b.size
        ):
            return None

        return np.concatenate(self.blocks)
