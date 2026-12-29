"""Real loopback HTTP, two simulated workers, no model or live service calls."""
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from concurrent.futures import ThreadPoolExecutor

import uvicorn
from jarvis.api import create_app


class HttpGate(unittest.TestCase):
    def test_background_job_does_not_block_new_requests(self):
        operator = "test-operator-" + "o"*40
        slow_token = "test-slow-" + "s"*40
        fast_token = "test-fast-" + "f"*40
        grants = {
            "slow": {"token": slow_token, "capabilities": ["test.echo"]},
            "fast": {"token": fast_token, "capabilities": ["test.echo"]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(Path(tmp)/"gate.sqlite3", operator, grants)
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
            thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
            release = threading.Event()
            claimed = threading.Event()

            def call(path, token=None, body=None, post=False):
                headers = {"Content-Type":"application/json"}
                if token:
                    headers["Authorization"] = "Bearer "+token
                request = Request(f"http://127.0.0.1:{port}"+path,
                                  data=json.dumps(body).encode() if body is not None else None,
                                  method="POST" if post else "GET", headers=headers)
                with build_opener(ProxyHandler({})).open(request, timeout=3) as response:
                    return json.load(response)

            def worker(name, token, pause=False):
                prefix = "/v1/workers/"+name
                call(prefix+"/heartbeat",token,{"available":True},True)
                task = call(prefix+"/claim",token,post=True)
                if pause:
                    claimed.set()
                    if not release.wait(5):
                        raise RuntimeError("Slow simulation test deadline")
                payload = "SIMULATED: "+task["request"]
                return call(prefix+f"/tasks/{task['id']}/finish",token,
                            {"token":task["token"],"state":"succeeded","payload":payload},True)

            def submit(text,key):
                return call("/v1/tasks",operator,{"request":text,"idempotency_key":key,
                                                "capability":"test.echo"},True)

            thread.start()
            try:
                deadline = time.monotonic()+5
                while not server.started and thread.is_alive() and time.monotonic()<deadline:
                    time.sleep(.02)
                self.assertTrue(server.started)
                slow = submit("long task","slow")
                with ThreadPoolExecutor(max_workers=2) as pool:
                    future = pool.submit(worker,"slow",slow_token,True)
                    try:
                        self.assertTrue(claimed.wait(3))
                        fast = submit("new request","fast")
                        quick = pool.submit(worker,"fast",fast_token)
                        self.assertEqual(quick.result(timeout=4)["state"],"succeeded")
                        self.assertEqual(call("/v1/tasks/"+slow["id"],operator)["state"],"running")
                        self.assertEqual(call("/v1/tasks/"+fast["id"],operator)["state"],"succeeded")
                    finally:
                        release.set()
                    self.assertEqual(future.result(timeout=4)["state"],"succeeded")
                events = call("/v1/tasks/"+slow["id"]+"/events",operator)
                self.assertEqual([e["action"] for e in events],["submitted","claimed","completed"])
            finally:
                release.set()
                server.should_exit = True
                thread.join(timeout=10)
                sock.close()
                self.assertFalse(thread.is_alive())
