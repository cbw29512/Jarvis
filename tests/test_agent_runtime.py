"""Exercise real worker machinery with fault-injected clients, never host models."""
import threading
import unittest
import time
from jarvis.agents.runtime import Agent
from jarvis.agents.profiles import adapters_for
from jarvis.transport.http import RemoteError


class Client:
    def __init__(self, *, lost_finish=False, fail_renew=False, available=True):
        self.calls = []
        self.lost_finish, self.fail_renew, self.available = lost_finish, fail_renew, available

    def call(self, op, **fields):
        self.calls.append((op, fields))
        if op == "heartbeat":
            return {"available": self.available, "capabilities": ["test.echo"]}
        if op == "claim":
            return {"id": "job", "token": "lease", "request": "hello",
                    "capability": "test.echo", "lease_seconds": .09}
        if op == "renew" and self.fail_renew:
            raise RemoteError(409)
        if op == "finish" and self.lost_finish:
            self.lost_finish = False
            raise OSError("simulated lost receipt")
        return {}


class AgentTests(unittest.TestCase):
    def test_renew_and_complete_once(self):
        client = Client(lost_finish=True)
        calls = []
        def action(text):
            calls.append(text)
            time.sleep(.11)
            return "hello"
        self.assertTrue(Agent(client, {"test.echo": action}).once())
        self.assertEqual(calls, ["hello"])
        self.assertGreaterEqual(sum(op == "renew" for op, _ in client.calls), 2)
        finishes = [fields for op, fields in client.calls if op == "finish"]
        self.assertEqual(len(finishes), 2)
        self.assertEqual(finishes[0], finishes[1])

    def test_lost_lease_never_commits(self):
        client = Client(fail_renew=True)
        def action(_):
            time.sleep(.08)
            return "stale"
        with self.assertRaises(RemoteError):
            Agent(client, {"test.echo": action}).once()
        self.assertNotIn("finish", [op for op, _ in client.calls])

    def test_failure_reports_sanitized_result(self):
        client = Client()
        def action(_):
            raise ValueError("private secret")
        Agent(client, {"test.echo": action}).once()
        finish = client.calls[-1][1]["body"]
        self.assertEqual(finish["state"], "failed")
        self.assertNotIn("private", finish["payload"])

    def test_busy_worker_does_not_claim(self):
        client = Client(available=False)
        self.assertFalse(Agent(client, {"test.echo": str}).once())
        self.assertEqual([op for op, _ in client.calls], ["heartbeat"])

    def test_excess_grants_fail_closed(self):
        client = Client()
        with self.assertRaises(RuntimeError):
            Agent(client, {}).once()
        self.assertEqual([op for op, _ in client.calls], ["heartbeat"])

    def test_profiles_reject_gpu_work_on_nucbox(self):
        with self.assertRaises(ValueError):
            adapters_for("nucbox", {"vision": {"model": "fake"}})
        with self.assertRaises(ValueError):
            adapters_for("macbookai", {"reasoning": {"token_file": "fake"}})
        self.assertEqual(set(adapters_for("windows", {"test.echo": {}})), {"test.echo"})
