"""Endpoint safety independent of the private archived VAD implementation."""
import tempfile
import unittest
from pathlib import Path
from jarvis.voice import VoiceController, VoiceOutbox
from jarvis.voice_endpoint import EndpointGate, PCM_BYTES


class Segmenter:
    def __init__(self):
        self.reset()

    def reset(self):
        self.active = False

    def feed(self, pcm):
        if pcm[0] == 1:
            self.active = True
        elif self.active:
            self.active = False
            return b"synthetic completed segment"
        return None


class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.mic = []
        self.outbox = VoiceOutbox(Path(self.temp.name)/"voice.db")
        self.controller = VoiceController(self.outbox, lambda epoch: self.mic.append("on"),
                                          lambda: self.mic.append("off"))
        self.gate = EndpointGate(self.controller, Segmenter(), backlog=1)
        self.epoch = self.gate.open()
        self.voice = bytes([1])*PCM_BYTES
        self.quiet = bytes(PCM_BYTES)

    def test_discontinuous_frames_disarm_not_submit(self):
        self.gate.feed(self.epoch, self.voice, 0)
        with self.assertRaises(ValueError):
            self.gate.feed(self.epoch, self.quiet, 1)
        self.assertIsNone(self.gate.epoch)
        self.assertEqual(self.mic[-1], "off")

    def test_backlog_overflow_fails_closed(self):
        self.gate.feed(self.epoch, self.voice, 0)
        self.assertIsNotNone(self.gate.feed(self.epoch, self.quiet, .04))
        self.gate.feed(self.epoch, self.voice, .08)
        with self.assertRaises(RuntimeError):
            self.gate.feed(self.epoch, self.quiet, .12)
        self.assertIsNone(self.gate.epoch)

    def test_cannot_rearm_active_generation(self):
        with self.assertRaises(RuntimeError):
            self.gate.open()
        self.assertEqual(self.mic, ["on"])

    def test_invalid_pcm_and_nonmonotonic_clock(self):
        with self.assertRaises(ValueError):
            self.gate.feed(self.epoch, b"short", 0)
        self.epoch = self.gate.open()
        self.gate.feed(self.epoch, self.voice, 1)
        with self.assertRaises(ValueError):
            self.gate.feed(self.epoch, self.quiet, .5)
        self.assertIsNone(self.gate.epoch)
