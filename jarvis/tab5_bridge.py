"""Shadow-only async adapter for the audited receiver's submit(message) seam."""
import asyncio
import logging
import time

from .transport.http import RemoteError

LOG = logging.getLogger(__name__)
REPLY_BYTES = 2048
REQUEST_BYTES = 800


def device_text(text, limit=REPLY_BYTES):
    """Keep full results in the coordinator; never split a UTF-8 code point."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("No displayable result")
    data = text.encode("utf-8")
    if len(data) <= limit:
        return text
    ending = "\n[Excerpt; full result in JARVIS dashboard]"
    budget = limit - len(ending.encode("utf-8"))
    if budget < 0:
        raise ValueError("Reply limit too small")
    return data[:budget].decode("utf-8", errors="ignore") + ending


class Tab5Bridge:
    """No listening socket, mic access, model invocation or install side effect."""
    def __init__(self, outbox, client, *, deadline=60, poll=0.25, clock=time.monotonic):
        if not 0 < poll <= deadline <= 60:
            raise ValueError("Invalid shadow timing")
        self.outbox, self.client = outbox, client
        self.deadline, self.poll, self.clock = deadline, poll, clock

    async def submit(self, message):
        if not isinstance(message, str) or not message.strip() or len(message.encode()) > REQUEST_BYTES:
            raise ValueError("Tab5 request invalid or exceeds audited device limit")
        try:
            key = await asyncio.to_thread(self.outbox.add, message.strip())
        except Exception as exc:
            LOG.warning("Could not persist voice submission: %s", type(exc).__name__)
            raise
        return await self.resume(key)

    async def resume(self, key):
        """Recover one recorded message; never automatically replay old work."""
        stop = self.clock() + self.deadline
        task_id = None
        while self.clock() < stop:
            try:
                if task_id is None:
                    task_id = await asyncio.to_thread(self.outbox.accept, key, self.client)
                row = await asyncio.to_thread(self.client.call, "task", id=task_id)
                if row.get("id") != task_id:
                    raise ValueError("Task acknowledgement mismatch")
                state = row.get("state")
                if state == "succeeded":
                    return device_text(row.get("result"))
                if state == "failed":
                    return device_text("JARVIS task failed. Check task " + task_id + " for details.")
                if state not in {"queued", "running"}:
                    raise ValueError("Unknown coordinator state")
            except RemoteError as exc:
                if exc.status < 500:
                    LOG.warning("Tab5 operation refused: %s", exc.status)
                    return "JARVIS request refused. Check the dashboard before repeating."
                LOG.warning("Temporary coordinator error; retaining submission key")
            except (OSError, TimeoutError):
                LOG.warning("Tab5 coordinator connection interrupted; retaining submission key")
            except Exception as exc:
                LOG.warning("Invalid Tab5 bridge state: %s", type(exc).__name__)
                raise
            remaining = stop - self.clock()
            if remaining > 0:
                await asyncio.sleep(min(self.poll, remaining))
        if task_id is not None:
            return device_text("JARVIS is still working. View task " + task_id + " in the dashboard.")
        return device_text("JARVIS submission is unconfirmed. Do not repeat; review the saved request " + key + ".")
