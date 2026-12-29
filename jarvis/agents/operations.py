"""Read-only evidence adapter, independent of any language model."""
import json
from datetime import datetime, timezone

from jarvis.transport.http import Loopback


class RPGHealth:
    def __init__(self, port):
        # The exact live state port must be confirmed during host preflight.
        self.transport = Loopback(f"http://127.0.0.1:{port}", timeout=3)

    def __call__(self, _request):
        # Ignore the prompt for mechanics. Only this fixed GET is possible.
        state = self.transport.request("GET", "/api/state")
        if not isinstance(state, dict) or not state:
            raise ValueError("RPG state endpoint did not return an object")
        # Only observations, never character data, secrets, or raw world state.
        return json.dumps({
            "kind": "read-only-observation",
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "source": "Configured RPG loopback /api/state",
            "http_status": 200,
            "json_object": True,
            "observed_fields": sorted(str(key) for key in state)[:20],
            "assessment": "The state endpoint responded. Full game health and progress are not established by this single sample.",
        }, ensure_ascii=False)


def echo(request):
    return "SYNTHETIC QUALIFICATION ONLY: " + request


class ReferenceLookup:
    """Retrieve source excerpts, never invent or promote them to verified facts."""
    def __init__(self, client):
        self.client = client

    def __call__(self, request):
        query = request.strip()
        if query.lower().startswith("look up "):
            query = query[8:].strip()
        if not query or len(query) > 500:
            raise ValueError("Specify a bounded reference-search query")
        rows = self.client.call("knowledge", body={"query": query})
        return json.dumps({
            "kind": "operator-provided references; not independently verified",
            "assessment": ("Matching excerpts found; check original source provenance."
                           if rows else "Unknown: no matching local reference was found."),
            "sources": rows,
        }, ensure_ascii=False)
