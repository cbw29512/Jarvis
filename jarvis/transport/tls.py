"""Bounded one-message mTLS transport, adapted from the established queue design."""
import json
import logging
import socket
import ssl
from pathlib import Path

from .http import RemoteError

LOG = logging.getLogger(__name__)
LIMIT = 65536


def context(directory, server=False):
    root = Path(directory)
    if server:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(root / "server.pem", root / "server.key")
        ctx.load_verify_locations(cafile=str(root / "ca.pem"))
        ctx.verify_mode = ssl.CERT_REQUIRED
    else:
        ctx = ssl.create_default_context(cafile=str(root / "ca.pem"))
        ctx.load_cert_chain(root / "worker.pem", root / "worker.key")
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def encode(value):
    raw = (json.dumps(value, ensure_ascii=False) + "\n").encode()
    if len(raw) > LIMIT:
        raise ValueError("Frame too large")
    return raw


def read_frame(stream):
    raw = stream.readline(LIMIT + 1)
    if not raw or len(raw) > LIMIT or not raw.endswith(b"\n"):
        raise ValueError("Incomplete or oversized frame")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Frame must be an object")
    return value


class TLSClient:
    def __init__(self, tls_context, host, port, server_name, actor, token, timeout=12):
        if not tls_context.check_hostname or tls_context.verify_mode != ssl.CERT_REQUIRED:
            raise ValueError("Server identity verification required")
        self.context, self.host, self.port = tls_context, host, port
        self.name, self.actor, self.token = server_name, actor, token
        self.timeout = timeout

    def call(self, op, **fields):
        try:
            with socket.create_connection((self.host, self.port), self.timeout) as raw:
                with self.context.wrap_socket(raw, server_hostname=self.name) as tls:
                    tls.settimeout(self.timeout)
                    tls.sendall(encode({"worker": self.actor, "token": self.token,
                                        "op": op, "fields": fields}))
                    with tls.makefile("rb") as stream:
                        result = read_frame(stream)
            if result.get("ok") is not True:
                raise RemoteError(result.get("status", 502))
            return result["data"]
        except Exception as exc:
            LOG.warning("TLS operation failed: %s / %s", op, type(exc).__name__)
            raise
