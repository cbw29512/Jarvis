"""Voice state and memory are tested without connecting a microphone."""
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from jarvis.api import create_app
from jarvis.wake import State, WakeSession

class WakeTests(unittest.TestCase):
    def test_natural_request_no_enter(self):
        wake = WakeSession()
        wake.talk(True)
        wake.final_text("Jarvis, make a comic", 1)
        self.assertIsNone(wake.tick(2))
        self.assertEqual(wake.tick(2.5),"make a comic")
        self.assertIsNone(wake.tick(5))

    def test_wake_and_separate_command(self):
        wake = WakeSession()
        wake.talk(True)
        wake.final_text("Hey Jarvis", 1)
        self.assertIsNone(wake.tick(4))
        wake.speech_started()
        wake.speech_ended(5)
        self.assertIsNone(wake.tick(9))  # final ASR is still pending
        wake.final_text("check progress", 9)
        self.assertEqual(wake.tick(10.5),"check progress")

    def test_silent_discards_unfinished_request(self):
        wake = WakeSession()
        wake.talk(True)
        wake.final_text("Jarvis, make a comic",1)
        wake.talk(False)
        self.assertEqual(wake.state,State.SILENT)
        self.assertIsNone(wake.tick(3))
        wake.final_text("Jarvis do this",4)
        self.assertIsNone(wake.tick(6))

    def test_no_accidental_mid_sentence_wake(self):
        wake = WakeSession()
        wake.talk(True)
        wake.final_text("Someone named Jarvis said hello",1)
        self.assertEqual(wake.state,State.WAITING)
        self.assertIsNone(wake.tick(3))

    def test_multi_segment_and_silence(self):
        wake = WakeSession()
        wake.talk(True)
        wake.final_text("Jarvis, please write",1)
        wake.speech_started()
        self.assertIsNone(wake.tick(4))
        wake.speech_ended(4)
        wake.final_text("a short story",4.1)
        self.assertEqual(wake.tick(5.7),"please write a short story")

    def test_expiration_and_length(self):
        wake = WakeSession(max_seconds=4,max_bytes=4)
        wake.talk(True)
        wake.final_text("Jarvis",1)
        self.assertIsNone(wake.tick(6))
        self.assertEqual(wake.state,State.WAITING)
        with self.assertRaises(ValueError):
            wake.final_text("Jarvis a very long request",7)
        self.assertEqual(wake.state,State.WAITING)

class KnowledgeTests(unittest.TestCase):
    def test_sourced_storage_and_restart(self):
        token = "test-only-"+"x"*40
        headers = {"Authorization":"Bearer "+token}
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"memory.sqlite3"
            data = {"title":"Comic guide","source":"local manual","version":"1",
                    "text":"Use four readable panels. Save the approved character reference."}
            with TestClient(create_app(db,token)) as client:
                before = client.get("/v1/knowledge/search?q=panels",headers=headers)
                self.assertEqual(before.json(),[])
                self.assertEqual(client.post("/v1/knowledge/documents",json=data).status_code,401)
                doc = client.post("/v1/knowledge/documents",headers=headers,json=data)
                self.assertEqual(doc.status_code,201,doc.text)
                self.assertEqual(client.post("/v1/knowledge/documents",headers=headers,json=data).status_code,200)
                self.assertEqual(client.get("/v1/knowledge/search?q=panels").status_code,401)
            with TestClient(create_app(db,token)) as client:
                found = client.get("/v1/knowledge/search?q=readable+panels",headers=headers)
                self.assertEqual(found.status_code,200,found.text)
                self.assertEqual(found.json()[0]["source"],"local manual")
                self.assertEqual(found.json()[0]["checksum"],doc.json()["checksum"])
                self.assertEqual(client.get("/v1/knowledge/search?q=unknown",headers=headers).json(),[])
