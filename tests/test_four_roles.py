"""Four independent role agents, actual TLS transport, actual durable coordinator."""
import json
import ssl
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from jarvis.api import create_app
from jarvis.agents.runtime import Agent
from jarvis.transport.gateway import Gateway
from jarvis.transport.http import Loopback, RemoteError
from jarvis.transport.tls import TLSClient, context
from jarvis.voice import VoiceController, VoiceOutbox
from support import make_certs, running_server, serve_app

ROLE_CAPS = {"nucbox": "operations.health", "windows": "engineering",
             "laptopai": "conversation", "macbookai": "reasoning"}
OP = "synthetic-operator-" + "a" * 40


class FourRoleTests(unittest.TestCase):
    def test_full_loopback_tls_voice_and_parallel_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dirs = make_certs(root, ["terminal", *ROLE_CAPS, "unknown"])
            tokens = {role: ("synthetic-"+role+"-"+"x"*40) for role in ROLE_CAPS}
            grants = {role: {"token": tokens[role], "capabilities": [cap]}
                      for role, cap in ROLE_CAPS.items()}
            db = root / "coordinator.sqlite3"
            with serve_app(create_app(db, OP, grants)) as api_port:
                upstream = Loopback(f"http://127.0.0.1:{api_port}")
                peers = {name: name for name in ["terminal", *ROLE_CAPS]}
                gateway = Gateway(("127.0.0.1", 0), context(dirs["server"], True),
                                  upstream, peers)
                with running_server(gateway) as port:
                    def client(actor, token, cert=None, name="jarvis.test"):
                        return TLSClient(context(dirs[cert or actor]), "127.0.0.1",
                                         port, name, actor, token)
                    terminal = client("terminal", OP)
                    # Wrong peer identity, role credential, and hostname fail closed.
                    for bad in (client("terminal", OP, "windows"),
                                client("terminal", OP, "unknown"),
                                client("terminal", tokens["windows"])):
                        with self.assertRaises(RemoteError):
                            bad.call("workers")
                    with self.assertRaises(ssl.SSLError):
                        client("terminal", OP, name="wrong.test").call("workers")
                    with self.assertRaises(RemoteError):
                        client("windows", tokens["windows"]).call("submit", body={})
                    # Synthetic finalized ASR enters actual voice outbox, not a
                    # direct scheduler call. No hardware is accessed.
                    mic = []
                    outbox = VoiceOutbox(root / "voice.sqlite3")
                    voice = VoiceController(outbox, lambda epoch: mic.append(epoch),
                                            lambda: mic.append("stopped"))
                    epoch = voice.talk(True)
                    voice.final_text(epoch, "Jarvis check NeverEnding RPG health", 1)
                    self.assertIsNone(voice.tick(2))
                    self.assertIsNotNone(voice.tick(2.5))
                    voice.talk(False)
                    self.assertEqual(mic, [epoch, "stopped"])
                    health_id, = outbox.flush(terminal)
                    self.assertEqual(outbox.flush(terminal), [])
                    ids = {"nucbox": health_id}
                    for role in ("windows", "laptopai", "macbookai"):
                        row = terminal.call("submit", body={"request": "Synthetic " + role,
                            "capability": ROLE_CAPS[role], "idempotency_key": role})
                        ids[role] = row["id"]
                    # Expert occupies a worker while independent role jobs finish.
                    begun, release = threading.Event(), threading.Event()
                    def adapter(role):
                        def perform(text):
                            if role == "macbookai":
                                begun.set()
                                if not release.wait(5):
                                    raise TimeoutError("test wait")
                            return "SIMULATED " + role + ": " + text
                        return perform
                    def run(role):
                        agent = Agent(client(role, tokens[role]), {ROLE_CAPS[role]: adapter(role)})
                        return agent.once()
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        mac = pool.submit(run, "macbookai")
                        try:
                            self.assertTrue(begun.wait(5))
                            futures = [pool.submit(run, role) for role in ("windows", "laptopai", "nucbox")]
                            self.assertTrue(all(f.result(timeout=5) for f in futures))
                            self.assertEqual(terminal.call("task", id=ids["macbookai"])["state"], "running")
                        finally:
                            release.set()
                        self.assertTrue(mac.result(timeout=5))
                    for role, ident in ids.items():
                        task = terminal.call("task", id=ident)
                        self.assertEqual(task["state"], "succeeded")
                        self.assertIn("SIMULATED " + role, task["result"])
                        events = terminal.call("events", id=ident)
                        self.assertEqual([e["action"] for e in events], ["submitted", "claimed", "completed"])
                    self.assertEqual(len(terminal.call("workers")), 4)
            with serve_app(create_app(db, OP)) as port:
                api = Loopback(f"http://127.0.0.1:{port}")
                self.assertEqual(len(api.request("GET", "/v1/tasks", OP)), 4)
                self.assertFalse(api.request("GET", "/health")["execution_enabled"])
