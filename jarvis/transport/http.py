"""Bounded HTTP to an explicit loopback service; never follow redirects."""
import http.client
import json
import logging
from urllib.parse import urlsplit

LOG = logging.getLogger(__name__)
MAX_BYTES = 2 * 1024 * 1024


class RemoteError(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Remote operation rejected ({status})")


class Loopback:
    def __init__(self, url, timeout=10):
        parts = urlsplit(url)
        if (parts.scheme != "http" or parts.hostname != "127.0.0.1"
                or not parts.port or parts.path not in ("", "/")
                or parts.username or parts.password or parts.query or parts.fragment):
            raise ValueError("Expected an explicit HTTP loopback host and port")
        self.port, self.timeout = parts.port, timeout

    def request(self, method, path, token=None, body=None):
        # Fixed destination and HTTPConnection prevent redirects or proxy use.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            if not path.startswith("/") or path.startswith("//"):
                raise ValueError("Invalid request path")
            headers = {"Accept": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            data = None
            if body is not None:
                headers["Content-Type"] = "application/json"
                data = json.dumps(body).encode()
                if len(data) > MAX_BYTES:
                    raise ValueError("Request too large")
            conn.request(method, path, body=data, headers=headers)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise RemoteError(response.status)
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("Response too large")
            return json.loads(raw)
        except Exception as exc:
            # Never log request bodies, credentials or server error bodies.
            LOG.warning("Loopback operation failed: %s", type(exc).__name__)
            raise
        finally:
            conn.close()
