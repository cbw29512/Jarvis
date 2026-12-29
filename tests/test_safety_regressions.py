"""Deployment boundary regressions discovered during the audit."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from jarvis.api import create_app
from jarvis.auth import parse_grants
from jarvis.store import TaskStore

OP = "test-only-" + "o" * 40
WORKER = "test-only-" + "w" * 40
H = {"Authorization": "Bearer " + WORKER}


class SafetyTests(unittest.TestCase):
    def test_database_same_version_not_jarvis(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "world.sqlite3"
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE world (id INTEGER)")
                db.execute("PRAGMA user_version=2")
            before = path.read_bytes()
            with self.assertRaises(RuntimeError):
                TaskStore(path).initialize()
            self.assertEqual(path.read_bytes(), before)

    def test_updated_resource_floor_requires_fresh_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sqlite3"
            grant = {"worker": {"token": WORKER, "capabilities": ["test.echo"]}}
            with TestClient(create_app(path, OP, grant)) as client:
                client.post("/v1/workers/worker/heartbeat", headers=H,
                            json={"available": True, "ram_free_mib": 100})
                client.post("/v1/tasks", headers={"Authorization":"Bearer " + OP},
                            json={"request":"test","idempotency_key":"key", "capability":"test.echo"})
            grant["worker"]["min_ram_mib"] = 500
            with TestClient(create_app(path, OP, grant)) as client:
                self.assertIsNone(client.post("/v1/workers/worker/claim", headers=H).json())

    def test_credential_with_newline_rejected(self):
        with self.assertRaises(ValueError):
            parse_grants(OP + "\n", {})

    def test_dashboard_assets_and_validation_redact(self):
        with tempfile.TemporaryDirectory() as tmp:
            with TestClient(create_app(Path(tmp) / "test.db", OP)) as client:
                for path in ("/dashboard", "/dashboard/style.css", "/dashboard/app.js"):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("default-src 'none'", response.headers["Content-Security-Policy"])
                invalid = client.post("/v1/tasks", headers={"Authorization":"Bearer " + OP},
                                      json={"request":"private", "idempotency_key":"bad secret"})
                self.assertEqual(invalid.status_code, 422)
                self.assertNotIn("secret", invalid.text)
