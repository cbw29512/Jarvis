import tempfile
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jarvis.learning import Learning
from jarvis.learning_api import learning_router
from jarvis.store import TaskStore

class LearningApiMvpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        store = TaskStore(Path(self.tmp.name) / "api.sqlite3")
        store.initialize()
        learning = Learning(store)
        learning.initialize()
        app = FastAPI()
        app.include_router(learning_router(learning, lambda: "operator"))
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_source_review_and_lesson_create(self):
        source = self.client.post("/v1/learning/sources", json={
            "source_type":"manual", "title":"IBM JCL Manual", "uri":"https://ibm.example/jcl",
            "version":"z/OS 3.1", "license":"IBM terms reviewed",
            "checksum":"b"*64, "scope":"nucbox"})
        self.assertEqual(source.status_code, 201)
        sid = source.json()["id"]
        review = self.client.post(f"/v1/learning/sources/{sid}/review", json={
            "status":"approved", "note":"Official source and usage terms checked."})
        self.assertEqual(review.status_code, 200)
        lesson = self.client.post("/v1/learning/lessons", json={
            "source_id":sid, "title":"DD statements", "subject":"Mainframe",
            "topic":"JCL", "level":"professional",
            "content":"A DD statement defines a data set.", "version":"1"})
        self.assertEqual(lesson.status_code, 201)

    def test_invalid_checksum_rejected(self):
        response = self.client.post("/v1/learning/sources", json={
            "source_type":"manual", "title":"Manual", "uri":"https://example.com",
            "version":"1", "license":"Apache-2.0", "checksum":"bad", "scope":"nucbox"})
        self.assertEqual(response.status_code, 422)

if __name__ == "__main__":
    unittest.main()
