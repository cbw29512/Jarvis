import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.security import HTTPBearer
from fastapi.testclient import TestClient
from jarvis.learning import Learning
from jarvis.store import TaskStore
from jarvis.worker_api import worker_router

class LearningWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        store = TaskStore(Path(self.tmp.name) / "worker.sqlite3")
        store.initialize()
        self.learning = Learning(store)
        self.learning.initialize()
        source = self.learning.register_source("operator", "manual", "IBM JCL Manual",
            "https://ibm.example/jcl", "z/OS 3.1", "IBM terms reviewed", "d" * 64, "nucbox")
        self.learning.review_source("operator", source["id"], "approved", "Official source and terms reviewed.")
        lesson = self.learning.add_lesson("operator", source["id"], "DD statements", "Mainframe",
            "JCL DD", "professional", "A DD statement defines a data set.", "1")
        self.learning.review_lesson("operator", lesson["id"], "approved", "Compared with vendor documentation.")
        grants = {
            "nucbox": SimpleNamespace(token="n" * 40, capabilities={"research"}, min_ram_mib=0, min_gpu_mib=0),
            "macbookai": SimpleNamespace(token="m" * 40, capabilities=set(), min_ram_mib=0, min_gpu_mib=0),
        }
        app = FastAPI()
        app.include_router(worker_router(None, grants, HTTPBearer(auto_error=False), None, self.learning))
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_nucbox_can_retrieve_only_approved_lessons(self):
        response = self.client.post("/v1/workers/nucbox/learning/search",
            headers={"Authorization": "Bearer " + "n" * 40}, json={"query": "DD statement"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["source_title"], "IBM JCL Manual")

    def test_macbook_without_research_grant_is_denied(self):
        response = self.client.post("/v1/workers/macbookai/learning/search",
            headers={"Authorization": "Bearer " + "m" * 40}, json={"query": "DD statement"})
        self.assertEqual(response.status_code, 403)

if __name__ == "__main__":
    unittest.main()