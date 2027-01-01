"""Narrow operation allowlist shared by local and mutually authenticated clients."""
import re
from uuid import UUID


def canonical_uuid(value):
    return str(UUID(value))


def http_operation(actor, op, fields):
    # Explicit fields avoid arbitrary path/method forwarding through the gateway.
    if not isinstance(fields, dict):
        raise ValueError("Operation fields must be an object")
    if actor == "terminal":
        if op == "submit" and set(fields) == {"body"}:
            return "POST", "/v1/tasks", fields["body"]
        if op in ("task", "events") and set(fields) == {"id"}:
            path = "/v1/tasks/" + canonical_uuid(fields["id"])
            return "GET", path + ("/events" if op == "events" else ""), None
        if op == "workers" and not fields:
            return "GET", "/v1/workers", None
        raise ValueError("Terminal operation not permitted")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", actor):
        raise ValueError("Invalid worker identity")
    prefix = "/v1/workers/" + actor
    if op == "heartbeat" and set(fields) == {"body"}:
        return "POST", prefix + "/heartbeat", fields["body"]
    if op == "knowledge" and set(fields) == {"body"}:
        return "POST", prefix + "/knowledge/search", fields["body"]
    if op == "learning" and set(fields) == {"body"}:
        return "POST", prefix + "/learning/search", fields["body"]
    if op == "claim" and not fields:
        return "POST", prefix + "/claim", None
    if op in ("renew", "finish") and set(fields) == {"id", "body"}:
        return "POST", prefix + "/tasks/" + canonical_uuid(fields["id"]) + "/" + op, fields["body"]
    raise ValueError("Worker operation not permitted")


class LocalClient:
    def __init__(self, transport, actor, token):
        self.transport, self.actor, self.token = transport, actor, token

    def call(self, op, **fields):
        method, path, body = http_operation(self.actor, op, fields)
        return self.transport.request(method, path, self.token, body)
