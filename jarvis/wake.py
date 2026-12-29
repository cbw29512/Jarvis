"""Pure state machine for finalized ASR segments; no audio or firmware access."""
import re
from enum import Enum


class State(str, Enum):
    SILENT = "silent"
    WAITING = "waiting"
    CAPTURING = "capturing"


class WakeSession:
    def __init__(self, quiet_seconds=1.5, max_seconds=30, max_bytes=4000):
        if not 0 < quiet_seconds < max_seconds or max_bytes < 1:
            raise ValueError("Invalid voice timing")
        self.quiet_seconds = quiet_seconds
        self.max_seconds = max_seconds
        self.max_bytes = max_bytes
        self.state = State.SILENT
        self._clear()

    def _clear(self):
        self.parts = []
        self.started = None
        self.quiet_since = None
        self.speaking = False
        self.pending_final = False

    def talk(self, enabled):
        """Switching Silent discards unfinished capture, never accepted jobs."""
        self._clear()
        self.state = State.WAITING if enabled else State.SILENT

    def speech_started(self):
        if self.state != State.SILENT:
            self.speaking = True
            self.pending_final = True
            self.quiet_since = None

    def speech_ended(self, timestamp):
        if self.state != State.SILENT:
            self.speaking = False
            self.quiet_since = timestamp

    def final_text(self, text, timestamp):
        if self.state == State.SILENT:
            return
        self.pending_final = False
        text = text.strip()
        if self.state == State.WAITING:
            # Wake words must occur at the start of a finalized utterance.
            match = re.match(r"^(?:hey\s+)?jarvis\b[\s,.:!?-]*", text, flags=re.I)
            if not match:
                return
            self.state = State.CAPTURING
            self.started = timestamp
            text = text[match.end():].strip()

        if text:
            self.parts.append(text)
        if not self.speaking:
            self.quiet_since = timestamp
        if len(" ".join(self.parts).encode("utf-8")) > self.max_bytes:
            self.talk(True)
            raise ValueError("Voice request exceeded limit; discarded")

    def tick(self, timestamp):
        """Return exactly one completed request, or None."""
        if self.state != State.CAPTURING:
            return None
        if timestamp - self.started >= self.max_seconds:
            self.talk(True)
            return None
        if (not self.parts or self.speaking or self.pending_final
                or self.quiet_since is None
                or timestamp - self.quiet_since < self.quiet_seconds):
            return None
        request = " ".join(self.parts)
        self.talk(True)
        return request
