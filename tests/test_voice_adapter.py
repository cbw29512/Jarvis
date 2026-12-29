"""Final ASR epochs and durable replay after an unacknowledged response."""
import tempfile
import unittest
from pathlib import Path
from jarvis.voice import VoiceOutbox, VoiceController


class Client:
    def __init__(self):
        self.keys = []
    def call(self, op, **fields):
        self.keys.append(fields["body"]["idempotency_key"])
        if len(self.keys) == 1:
            raise OSError("lost accepted receipt")
        return {"id": "acknowledged-task"}


class VoiceAdapterTests(unittest.TestCase):
    def test_replay_preserves_key_after_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.db"
            outbox = VoiceOutbox(path)
            key = outbox.add("hello")
            client = Client()
            self.assertEqual(outbox.flush(client), [])
            restarted = VoiceOutbox(path)
            self.assertEqual(restarted.flush(client), ["acknowledged-task"])
            self.assertEqual(client.keys, [key, key])
            self.assertEqual(restarted.flush(client), [])

    def test_late_callback_cannot_activate_new_epoch(self):
        with tempfile.TemporaryDirectory() as tmp:
            voice = VoiceController(VoiceOutbox(Path(tmp) / "voice.db"), lambda _e: None, lambda: None)
            old = voice.talk(True)
            voice.talk(False)
            new = voice.talk(True)
            voice.final_text(old, "Jarvis unwanted", 1)
            self.assertIsNone(voice.tick(4))
            voice.final_text(new, "Jarvis hello", 5)
            self.assertIsNotNone(voice.tick(7))
