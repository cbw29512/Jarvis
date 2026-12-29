"""Worker contracts, concurrency and lease safety with an injected test clock."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient

from jarvis.api import create_app
from jarvis.scheduler import Scheduler
from jarvis.store import Conflict, TaskStore
from jarvis.auth import parse_grants

OP = "operator-test-" + "a"*32
W1 = "worker-alpha-test-" + "b"*32
W2 = "worker-beta-test-" + "c"*32

def headers(token):
    return {"Authorization":f"Bearer {token}"}

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"work.sqlite3"
        self.store = TaskStore(self.path)
        self.store.initialize()
        self.timestamp = 1000
        self.scheduler = Scheduler(self.store, clock=lambda: self.timestamp)
        self.scheduler.heartbeat("a", {"reasoning"}, True, 1000, None)
        self.scheduler.heartbeat("b", {"artwork"}, True, 1000, None)

    def submit(self, capability="reasoning", priority=5):
        return self.store.submit("operator", uuid4().hex, "a test request", priority, capability)[0]

    def test_capability_priority_busy(self):
        art = self.submit("artwork", 9)
        low = self.submit(priority=1)
        high = self.submit(priority=8)
        a = self.scheduler.claim("a", {"reasoning"})
        self.assertEqual(a["id"], high["id"])
        self.assertIsNone(self.scheduler.claim("a", {"reasoning"}))
        b = self.scheduler.claim("b", {"artwork"})
        self.assertEqual(b["id"], art["id"])
        self.assertEqual(self.store.get("operator", low["id"])["state"], "queued")

    def test_expiry_and_stale_result(self):
        task = self.submit()
        claimed = self.scheduler.claim("a", {"reasoning"})
        self.timestamp += 61
        self.scheduler.reap()
        self.assertEqual(self.store.get("operator", task["id"])["state"], "queued")
        with self.assertRaises(Conflict):
            self.scheduler.finish("a", task["id"], claimed["token"], "succeeded", "old")
        self.scheduler.heartbeat("a", {"reasoning"}, True, 1000, None)
        new = self.scheduler.claim("a", {"reasoning"})
        self.assertNotEqual(new["token"], claimed["token"])
        self.timestamp += 61
        self.scheduler.reap()
        self.assertEqual(self.store.get("operator", task["id"])["state"], "failed")

    def test_side_effect_job_never_auto_retries(self):
        task = self.submit("artwork")
        self.scheduler.claim("b", {"artwork"})
        self.timestamp += 61
        self.scheduler.reap()
        row = self.store.get("operator", task["id"])
        self.assertEqual(row["state"], "failed")
        self.assertIn("review", row["error"])

    def test_finish_replay_and_restart(self):
        task = self.submit()
        claim = self.scheduler.claim("a", {"reasoning"})
        with self.assertRaises(Conflict):
            self.scheduler.finish("b", task["id"], claim["token"], "succeeded", "answer")
        self.assertFalse(self.scheduler.finish("a", task["id"], claim["token"], "succeeded", "answer")["replayed"])
        reconstructed = Scheduler(TaskStore(self.path), clock=lambda: self.timestamp)
        self.assertTrue(reconstructed.finish("a", task["id"], claim["token"], "succeeded", "answer")["replayed"])
        with self.assertRaises(Conflict):
            reconstructed.finish("a", task["id"], claim["token"], "succeeded", "different")
        row = self.store.get("operator", task["id"])
        self.assertEqual(row["result"], "answer")
        self.assertNotIn("token", row)
        self.assertEqual([ev["action"] for ev in self.store.events("operator", task["id"])],
                         ["submitted","claimed","completed"])

    def test_renew_and_offline_workers(self):
        self.submit()
        claim = self.scheduler.claim("a", {"reasoning"})
        self.timestamp += 45
        self.assertFalse(self.scheduler.status()[0]["online"])
        self.scheduler.renew("a", claim["id"], claim["token"])
        self.timestamp += 20
        self.scheduler.reap()
        self.assertEqual(self.store.get("operator", claim["id"])["state"],"running")
        self.assertIsNone(self.scheduler.claim("a", {"reasoning"}))

    def test_concurrent_claim_once(self):
        self.scheduler.heartbeat("b", {"reasoning"}, True, 1000, None)
        self.submit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda w:self.scheduler.claim(w, {"reasoning"}), ("a","b")))
        self.assertEqual(sum(x is not None for x in results), 1)

    def test_denied_or_resource_limited_worker(self):
        grants = {"alpha":{"token":W1,"capabilities":["reasoning"],"min_ram_mib":2048},
                  "beta":{"token":W2,"capabilities":["artwork"]}}
        with TestClient(create_app(self.path, OP, grants)) as client:
            self.submit()
            url = "/v1/workers/alpha"
            self.assertEqual(client.post(url+"/claim",headers=headers(OP)).status_code,401)
            self.assertEqual(client.post(url+"/claim",headers=headers(W2)).status_code,401)
            self.assertEqual(client.get("/v1/tasks", headers=headers(W1)).status_code,401)
            heartbeat = client.post(url+"/heartbeat",headers=headers(W1),json={"available":True,"ram_free_mib":100}).json()
            self.assertFalse(heartbeat["available"])
            self.assertIsNone(client.post(url+"/claim",headers=headers(W1)).json())
            heartbeat = client.post(url+"/heartbeat",headers=headers(W1),json={"available":True,"ram_free_mib":3000}).json()
            self.assertTrue(heartbeat["available"])
            response = client.post(url+"/claim",headers=headers(W1))
            self.assertEqual(response.status_code,200,response.text)
            task = response.json()
            reply = client.post(url+f"/tasks/{task['id']}/finish",headers=headers(W1),
                                json={"token":task["token"],"state":"succeeded","payload":"test reply"})
            self.assertEqual(reply.status_code,200,reply.text)

    def test_no_duplicate_credentials(self):
        with self.assertRaises(ValueError):
            parse_grants(OP, {"worker":{"token":OP,"capabilities":["reasoning"]}})
