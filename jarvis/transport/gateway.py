"""Translate authenticated, actor-bound TLS frames into the loopback API."""
import logging
import socketserver
import ssl
import threading

from .http import RemoteError
from .operations import http_operation
from .tls import encode, read_frame

LOG = logging.getLogger(__name__)


class Gateway(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, tls_context, transport, peers):
        if tls_context.verify_mode != ssl.CERT_REQUIRED:
            raise ValueError("Client certificates required")
        if not peers or len(set(peers.values())) != len(peers):
            raise ValueError("Each certificate must map to a unique actor")
        self.context, self.transport, self.peers = tls_context, transport, dict(peers)
        # Bound concurrent connections including incomplete TLS handshakes.
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(address, Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            request.settimeout(10)
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            self.shutdown_request(request)
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            with self.server.context.wrap_socket(self.request, server_side=True) as tls:
                tls.settimeout(10)
                with tls.makefile("rb") as stream:
                    try:
                        names = [v for rdn in tls.getpeercert().get("subject", ())
                                 for k, v in rdn if k == "commonName"]
                        actor = self.server.peers.get(names[0]) if len(names) == 1 else None
                        req = read_frame(stream)
                        if (not actor or req.get("worker") != actor
                                or set(req) != {"worker", "token", "op", "fields"}
                                or not isinstance(req["token"], str)):
                            raise RemoteError(401)
                        method, path, body = http_operation(actor, req["op"], req["fields"])
                        result = self.server.transport.request(method, path, req["token"], body)
                        reply = {"ok": True, "data": result}
                    except RemoteError as exc:
                        reply = {"ok": False, "status": exc.status, "error": "Rejected"}
                    except (ValueError, TypeError, KeyError):
                        reply = {"ok": False, "status": 400, "error": "Invalid operation"}
                    except Exception as exc:
                        LOG.warning("Gateway upstream failure: %s", type(exc).__name__)
                        reply = {"ok": False, "status": 503, "error": "Unavailable"}
                    tls.sendall(encode(reply))
        except (OSError, ValueError) as exc:
            LOG.warning("Gateway connection closed: %s", type(exc).__name__)
