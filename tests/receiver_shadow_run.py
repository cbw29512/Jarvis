"""Run the optional, hash-verified receiver shadow test with temporary resources."""
import argparse
import asyncio
import logging
import sys
import tempfile
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer

from receiver_shadow_gate import (verify_sources, exchange, WhisperFixture, OP,
                                  WORK, HEARD, ANSWER, HASHES)
from jarvis.api import create_app
from jarvis.agents.runtime import Agent
from jarvis.tab5_bridge import Tab5Bridge
from jarvis.transport.gateway import Gateway
from jarvis.transport.http import Loopback
from jarvis.transport.tls import TLSClient, context
from jarvis.voice import VoiceOutbox
from support import make_certs, running_server, serve_app

LOG = logging.getLogger(__name__)


def main(archive):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        sources = root / "verified_transport"
        verify_sources(archive, sources)
        print(f"PASS: {len(HASHES)} archived receiver files matched audited hashes", flush=True)
        sys.path.insert(0, str(sources))
        certs = make_certs(root, ["device", "terminal", "expert"])
        grants = {"expert": {"token": WORK, "capabilities": ["conversation"]}}
        with serve_app(create_app(root / "tasks.db", OP, grants)) as api_port:
            upstream = Loopback(f"http://127.0.0.1:{api_port}")
            gateway = Gateway(("127.0.0.1", 0), context(certs["server"], True),
                              upstream, {"terminal": "terminal", "expert": "expert"})
            mock_whisper = ThreadingHTTPServer(("127.0.0.1", 0), WhisperFixture)
            with running_server(gateway) as port, running_server(mock_whisper) as whisper_port:
                def client(actor, token):
                    return TLSClient(context(certs[actor]), "127.0.0.1", port,
                                     "jarvis.test", actor, token)
                terminal = client("terminal", OP)
                agent = Agent(client("expert", WORK), {"conversation": lambda _prompt: ANSWER}, poll=.02)
                stopped = threading.Event()
                worker = threading.Thread(target=agent.serve, args=(stopped,), daemon=True)
                worker.start()
                try:
                    bridge = Tab5Bridge(VoiceOutbox(root / "outbox.db"), terminal, deadline=5, poll=.02)
                    asyncio.run(exchange(bridge, whisper_port, certs))
                    tasks = upstream.request("GET", "/v1/tasks", OP)
                    assert len(tasks) == 1 and tasks[0]["state"] == "succeeded"
                    assert tasks[0]["request"] == HEARD and tasks[0]["result"] == ANSWER
                    events = terminal.call("events", id=tasks[0]["id"])
                    assert [e["action"] for e in events] == ["submitted", "claimed", "completed"]
                finally:
                    stopped.set()
                    worker.join(5)
                    if worker.is_alive():
                        raise RuntimeError("Synthetic worker did not stop")
        print("PASS: audited PNY1 receiver + synthetic Whisper + TLS + JARVIS + text/audio + Silent drain")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args()
    try:
        main(args.archive.resolve())
    except Exception:
        LOG.exception("Receiver shadow gate failed")
        raise SystemExit(1)
