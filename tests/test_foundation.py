"""Exercise the actual API against temporary databases; no external services."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from jarvis.api import create_app
from jarvis.store import TaskStore

# Deliberately fake test-only credential, never used in deployments.
TOKEN = "unit-test-only-" + "x" * 48
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
BODY = {"request": "Test queue request", "idempotency_key": "test-1"}


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite3"

    def client(self):
        return TestClient(create_app(self.path, TOKEN))

    def test_health_and_auth(self):
        with self.client() as client:
            health = client.get("/health").json()
            self.assertFalse(health["execution_enabled"])
            for method, path in (
                ("GET", "/v1/tasks"), ("POST", "/v1/tasks"),
                ("GET", f"/v1/tasks/{uuid4()}"),
                ("GET", f"/v1/tasks/{uuid4()}/events"),
            ):
                result = client.request(method, path, json=BODY)
                self.assertEqual(result.status_code, 401)
            self.assertEqual(client.get("/v1/tasks", headers={
                "Authorization": "Bearer wrong"
            }).status_code, 401)

    def test_create_replay_and_conflict(self):
        with self.client() as client:
            first = client.post("/v1/tasks", json=BODY, headers=HEADERS)
            self.assertEqual(first.status_code, 201, first.text)
            task = first.json()
            self.assertEqual(task["state"], "queued")
            repeat = client.post("/v1/tasks", json=BODY, headers=HEADERS)
            self.assertEqual(repeat.status_code, 200)
            self.assertEqual(task, repeat.json())
            bad = client.post("/v1/tasks", json={**BODY, "priority": 9}, headers=HEADERS)
            self.assertEqual(bad.status_code, 409)
            events = client.get(f"/v1/tasks/{task['id']}/events", headers=HEADERS).json()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["action"], "submitted")

    def test_restart_and_listing(self):
        with self.client() as client:
            task = client.post("/v1/tasks", json=BODY, headers=HEADERS).json()
        with self.client() as client:
            self.assertEqual(client.get(f"/v1/tasks/{task['id']}", headers=HEADERS).json(), task)
            self.assertEqual(client.get("/v1/tasks", headers=HEADERS).json(), [task])
            self.assertEqual(client.get(f"/v1/tasks/{uuid4()}", headers=HEADERS).status_code, 404)

    def test_validation(self):
        with self.client() as client:
            for changes in ({"request": "  "}, {"priority": 10}, {"priority": True},
                            {"idempotency_key": "invalid key"}, {"extra": "no"}):
                result = client.post("/v1/tasks", json={**BODY, **changes}, headers=HEADERS)
                self.assertEqual(result.status_code, 422, result.text)
            self.assertEqual(client.get("/v1/tasks?limit=101", headers=HEADERS).status_code, 422)
            self.assertEqual(client.get("/v1/tasks", headers=HEADERS).json(), [])

    def test_concurrent_replay(self):
        store = TaskStore(self.path)
        store.initialize()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: store.submit("operator", "same", "hello", 5), range(20)))
        self.assertEqual(len({row["id"] for row, _ in results}), 1)
        self.assertEqual(sum(created for _, created in results), 1)
        self.assertEqual(len(store.events("operator", results[0][0]["id"])), 1)

    def test_atomic_event_failure(self):
        store = TaskStore(self.path)
        store.initialize()
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TRIGGER reject_event BEFORE INSERT ON task_events
                          BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            store.submit("operator", "atomic", "hello", 5)
        self.assertEqual(store.list("operator", 100), [])

    def test_unrecognized_schema_refused(self):
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE unrelated (id INTEGER)")
        with self.assertRaises(RuntimeError):
            TaskStore(self.path).initialize()

    def test_owner_isolation(self):
        store = TaskStore(self.path)
        store.initialize()
        task, _ = store.submit("operator", "test", "request", 5)
        self.assertIsNone(store.get("other", task["id"]))
        self.assertIsNone(store.events("other", task["id"]))
        self.assertEqual(store.list("other", 100), [])
