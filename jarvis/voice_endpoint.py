"""Bind the audited PCM segmenter to existing WakeSession and VoiceController."""
import logging
import math
from collections import deque
from dataclasses import dataclass

LOG = logging.getLogger(__name__)
PCM_BYTES = 1280
FRAME_SECONDS = .04


@dataclass(frozen=True)
class Segment:
    epoch: int
    sequence: int
    pcm: bytes


class EndpointGate:
    """One receiver event loop; actual VAD and microphone callbacks are injected."""
    def __init__(self, controller, segmenter, backlog=8, freshness=.25):
        if backlog < 1 or not 0 < freshness:
            raise ValueError("Invalid endpoint bounds")
        self.controller, self.segmenter = controller, segmenter
        self.backlog, self.freshness = backlog, freshness
        self.quiet_frames = math.ceil(controller.wake.quiet_seconds / FRAME_SECONDS)
        self.pending = deque()
        self.epoch = None
        self._reset()

    def _reset(self):
        self.pending.clear()
        self.segmenter.reset()
        self.sequence = 0
        self.idle_frames = 0
        self.last_frame = None
        self.last_event = None
        self.emitted = False

    def open(self):
        if self.epoch is not None:
            raise RuntimeError("Close the current endpoint before rearming")
        self._reset()
        self.epoch = self.controller.talk(True)
        return self.epoch

    def close(self):
        self.epoch = None
        self._reset()
        self.controller.talk(False)

    def _valid(self, epoch):
        return self.epoch is not None and epoch == self.epoch and not self.emitted

    def _time(self, timestamp):
        if not isinstance(timestamp, (int, float)) or not math.isfinite(timestamp):
            raise ValueError("Invalid endpoint timestamp")
        if self.last_event is not None and timestamp < self.last_event:
            raise ValueError("Endpoint timestamps must be monotonic")
        self.last_event = timestamp

    def _failure(self, exc):
        LOG.warning("Endpoint disarmed: %s", type(exc).__name__)
        # A stop error still propagates; never claim physical shutdown succeeded.
        self.close()

    def feed(self, epoch, pcm, timestamp):
        if not self._valid(epoch):
            return None
        try:
            self._time(timestamp)
            if not isinstance(pcm, bytes) or len(pcm) != PCM_BYTES:
                raise ValueError("Invalid PCM frame")
            if self.last_frame is not None and timestamp - self.last_frame > self.freshness:
                # A broken audio stream cannot be interpreted as user silence.
                raise ValueError("PCM stream interrupted")
            self.last_frame = timestamp
            previous = self.segmenter.active
            data = self.segmenter.feed(pcm)
            active = self.segmenter.active
            self.idle_frames = 0 if active else self.idle_frames + 1
            if not previous and active:
                self.controller.speech_started(epoch)
            if previous and not active:
                self.controller.speech_ended(epoch, timestamp)
                if data is None:
                    self.controller.final_text(epoch, "", timestamp)
            if data is not None:
                if len(self.pending) >= self.backlog:
                    raise RuntimeError("ASR backlog full")
                self.sequence += 1
                self.pending.append(self.sequence)
                return Segment(epoch, self.sequence, data)
            return None
        except Exception as exc:
            self._failure(exc)
            raise

    def complete(self, epoch, sequence, text, timestamp):
        if not self._valid(epoch):
            return
        try:
            self._time(timestamp)
            if not self.pending or self.pending[0] != sequence:
                raise ValueError("Unexpected ASR result sequence")
            self.pending.popleft()
            self.controller.final_text(epoch, text, timestamp)
        except Exception as exc:
            self._failure(exc)
            raise

    def tick(self, epoch, timestamp):
        if not self._valid(epoch):
            return None
        try:
            self._time(timestamp)
            if (self.pending or self.segmenter.active or self.last_frame is None
                    or timestamp - self.last_frame > self.freshness
                    or self.idle_frames < self.quiet_frames):
                return None
            key = self.controller.tick(timestamp)
            if key is not None:
                # An accepted outbox record is never cancelled by Silent.
                self.emitted = True
            return key
        except Exception as exc:
            self._failure(exc)
            raise
