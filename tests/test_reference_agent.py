import json
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from jarvis.api import create_app
from jarvis.agents.operations import ReferenceLookup
from jarvis.agents.runtime import Agent
from jarvis.transport.operations import LocalClient, http_operation
from support import serve_app
from jarvis.transport.http import Loopback

OP = "synthetic-op-" + "o"*40
RESEARCH = "synthetic-research-" + "r"*40
OTHER = "synthetic-other-" + "a"*40


class ReferenceTest(unittest.TestCase):
    def test_scoped_reference_with_sources_and_unknown(self):
        grants = {"nucbox": {"token": RESEARCH, "capabilities": ["research"]},
                  "other": {"token": OTHER, "capabilities": ["test.echo"]}}
        with tempfile.TemporaryDirectory() as tmp, serve_app(create_app(
                Path(tmp)/"test.sqlite3", OP, grants)) as port:
            transport = Loopback(f"http://127.0.0.1:{port}")
            transport.request("POST", "/v1/knowledge/documents", OP, {
                "title":"Synthetic manual", "source":"test reference", "version":"1",
                "text":"The synthetic widget supports a violet mode."})
            terminal = LocalClient(transport, "terminal", OP)
            client = LocalClient(transport, "nucbox", RESEARCH)
            agent = Agent(client, {"research": ReferenceLookup(client)})
            for phrase, found in (("look up violet", True), ("look up nonexistent", False)):
                task = terminal.call("submit", body={"request":phrase,"capability":"research",
                                                     "idempotency_key":phrase.replace(" ","-")})
                self.assertTrue(agent.once())
                result = json.loads(terminal.call("task", id=task["id"])["result"])
                self.assertEqual(bool(result["sources"]), found)
                if found:
                    self.assertEqual(result["sources"][0]["source"], "test reference")
                    self.assertEqual(len(result["sources"][0]["checksum"]), 64)
                else:
                    self.assertIn("Unknown", result["assessment"])
            from jarvis.transport.http import RemoteError
            with self.assertRaises(RemoteError) as cm:
                LocalClient(transport,"other",OTHER).call("knowledge",body={"query":"violet"})
            self.assertEqual(cm.exception.status,403)

    def test_terminal_cannot_use_worker_knowledge_path(self):
        with self.assertRaises(ValueError):
            http_operation("terminal","knowledge",{"body":{"query":"x"}})
