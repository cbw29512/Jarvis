"""Receiver-compatible adapter, bounded responses and durable replay."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from jarvis.tab5_bridge import Tab5Bridge, device_text
from jarvis.voice import VoiceOutbox


class Client:
    def __init__(self, state="succeeded", lose=False):
        self.keys = []
        self.state = state
        self.lose = lose

    def call(self, operation, **fields):
        if operation == "submit":
            self.keys.append(fields["body"]["idempotency_key"])
            if self.lose:
                self.lose = False
                raise OSError("test lost receipt")
            return {"id": "test-task"}
        return {"id": fields["id"], "state": self.state, "result": "Answer"}


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_lost_receipt_reuses_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = Client(lose=True)
            outbox = VoiceOutbox(Path(tmp)/"voice.db")
            bridge = Tab5Bridge(outbox, client, deadline=1, poll=.01)
            self.assertEqual(await bridge.submit("test"), "Answer")
            self.assertEqual(len(client.keys), 2)
            self.assertEqual(client.keys[0], client.keys[1])
            self.assertEqual(await bridge.resume(client.keys[0]), "Answer")
            self.assertEqual(len(client.keys), 2)

    async def test_accepted_slow_job_remains_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = Client(state="running")
            outbox = VoiceOutbox(Path(tmp)/"voice.db")
            bridge = Tab5Bridge(outbox, client, deadline=.04, poll=.01)
            result = await bridge.submit("test")
            self.assertIn("still working", result)
            self.assertEqual(outbox.lookup(client.keys[0])["task_id"], "test-task")
            client.state = "succeeded"
            self.assertEqual(await bridge.resume(client.keys[0]), "Answer")
            self.assertEqual(len(client.keys), 1)

    async def test_failed_job_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = Tab5Bridge(VoiceOutbox(Path(tmp)/"voice.db"), Client(state="failed"))
            self.assertIn("task failed", await bridge.submit("test"))

    async def test_invalid_request_never_touches_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = Client()
            bridge = Tab5Bridge(VoiceOutbox(Path(tmp)/"voice.db"), client)
            for message in ("", " ", "é"*401):
                with self.assertRaises(ValueError):
                    await bridge.submit(message)
            self.assertEqual(client.keys, [])

    def test_multibyte_reply_bounded(self):
        text = "😀"*1000
        result = device_text(text)
        self.assertLessEqual(len(result.encode()), 2048)
        self.assertIn("Excerpt", result)
        self.assertEqual(device_text("small"), "small")
