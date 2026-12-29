"""One lease at a time; keep renewal alive while the bounded adapter runs."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

from jarvis.transport.http import RemoteError

LOG = logging.getLogger(__name__)


class Agent:
    def __init__(self, client, adapters, probe=lambda: {"available": True},
                 poll=2, retry_delay=5, clock=time.monotonic):
        self.client, self.adapters, self.probe = client, dict(adapters), probe
        self.poll, self.retry_delay, self.clock = poll, retry_delay, clock

    def once(self):
        # This heartbeat is a capacity report, separate from lease renewal.
        status = self.client.call("heartbeat", body=self.probe())
        allowed = set(status["capabilities"])
        if not status["available"] or not allowed:
            return False
        if not allowed <= self.adapters.keys():
            # Never claim a job that the actual local adapters cannot execute.
            raise RuntimeError("Grant exceeds configured adapter capabilities")
        job = self.client.call("claim")
        if job is None:
            return False
        LOG.info("Claimed task %s (%s)", job["id"], job["capability"])
        lease = {"id": job["id"], "body": {"token": job["token"]}}
        interval = min(15.0, job["lease_seconds"] / 3)
        if interval <= 0:
            raise ValueError("Invalid lease duration")
        # Local operations are bounded and read-only. If the lease is lost, wait
        # for the adapter to return but never commit its stale result.
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.adapters[job["capability"]], job["request"])
            while True:
                try:
                    result = future.result(timeout=interval)
                    if not isinstance(result, str) or not result.strip():
                        raise ValueError("Invalid adapter output")
                    # Preserve JSON/evidence as a whole; never silently truncate it.
                    if len(result) > 12000:
                        raise ValueError("Adapter output too long")
                    finish = {"state": "succeeded", "payload": result}
                    break
                except FutureTimeout:
                    if future.done():
                        finish = {"state": "failed", "payload": "Adapter timeout"}
                        break
                    self.client.call("renew", **lease)
                except Exception as exc:
                    LOG.warning("Adapter failed for %s: %s", job["id"], type(exc).__name__)
                    finish = {"state": "failed", "payload": "Adapter failed: " + type(exc).__name__}
                    break
        # Retry only the completion receipt (identical lease & outcome), not the work.
        arguments = {"id": job["id"], "body": {**lease["body"], **finish}}
        try:
            self.client.call("finish", **arguments)
        except RemoteError as exc:
            if exc.status < 500:
                raise
            self.client.call("finish", **arguments)
        except (OSError, ConnectionError):
            self.client.call("finish", **arguments)
        LOG.info("Task %s finished (%s)", job["id"], finish["state"])
        return True

    def serve(self, stop):
        while not stop.is_set():
            try:
                if not self.once():
                    stop.wait(self.poll)
            except Exception as exc:
                LOG.warning("Worker cycle interrupted: %s; backing off", type(exc).__name__)
                stop.wait(self.retry_delay)
