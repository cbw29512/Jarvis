"""Transactional worker leases. Workers never read the SQLite file remotely."""
import hashlib
import hmac
import json
import logging
import secrets
import time

from .contracts import MAX_ATTEMPTS, RETRYABLE
from .store import Conflict, now

LOG = logging.getLogger(__name__)


def digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def event(db, task_id, actor, action, outcome):
    db.execute(
        """INSERT INTO task_events(task_id,timestamp,actor,action,outcome)
           VALUES (?,?,?,?,?)""", (task_id, now(), actor, action, outcome),
    )


class Scheduler:
    def __init__(self, store, clock=time.time, lease_seconds=60, stale_seconds=30):
        self.store = store
        self.clock = clock
        self.lease_seconds = lease_seconds
        self.stale_seconds = stale_seconds

    def heartbeat(self, worker, capabilities, available, ram, gpu):
        with self.store.connect() as db, db:
            db.execute(
                """INSERT INTO workers VALUES (?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET capabilities=excluded.capabilities,
                   available=excluded.available,last_seen=excluded.last_seen,
                   ram_free_mib=excluded.ram_free_mib,gpu_free_mib=excluded.gpu_free_mib""",
                (worker, json.dumps(sorted(capabilities)), int(available),
                 self.clock(), ram, gpu),
            )

    def status(self):
        timestamp = self.clock()
        with self.store.connect() as db:
            rows = [dict(row) for row in db.execute("SELECT * FROM workers ORDER BY id")]
        for row in rows:
            row["online"] = timestamp - row["last_seen"] <= self.stale_seconds
            row["available"] = bool(row["available"]) and row["online"]
            row["capabilities"] = json.loads(row["capabilities"])
        return rows

    def recover(self, db, timestamp):
        # Expired side-effecting tasks never auto-retry: a file may already exist.
        expired = db.execute(
            """SELECT t.* FROM tasks t JOIN leases l ON t.id=l.task_id
               WHERE t.state='running' AND l.expires<=?""", (timestamp,),
        ).fetchall()
        for task in expired:
            retry = task["capability"] in RETRYABLE and task["attempts"] < MAX_ATTEMPTS
            state = "queued" if retry else "failed"
            error = None if retry else "Lease expired; review required"
            db.execute("UPDATE tasks SET state=?,error=?,updated_at=? WHERE id=?",
                       (state, error, now(), task["id"]))
            db.execute("DELETE FROM leases WHERE task_id=?", (task["id"],))
            event(db, task["id"], "coordinator", "lease_expired", state)

    def reap(self):
        with self.store.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.recover(db, self.clock())

    def claim(self, worker, capabilities, min_ram=0, min_gpu=0):
        with self.store.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            timestamp = self.clock()
            self.recover(db, timestamp)
            row = db.execute("SELECT * FROM workers WHERE id=?", (worker,)).fetchone()
            if (not row or not row["available"]
                    or timestamp - row["last_seen"] > self.stale_seconds):
                return None
            if ((min_ram and (row["ram_free_mib"] is None or row["ram_free_mib"] < min_ram))
                    or (min_gpu and (row["gpu_free_mib"] is None or row["gpu_free_mib"] < min_gpu))
                    or set(json.loads(row["capabilities"])) != set(capabilities)):
                # A changed grant requires a fresh heartbeat.
                return None
            if db.execute("SELECT 1 FROM leases WHERE worker_id=?", (worker,)).fetchone():
                return None
            if not capabilities:
                return None
            placeholders = ",".join("?" for _ in capabilities)
            task = db.execute(
                f"""SELECT * FROM tasks WHERE state='queued' AND capability IN ({placeholders})
                    ORDER BY priority DESC, created_at, id LIMIT 1""", tuple(capabilities),
            ).fetchone()
            if not task:
                return None
            token = secrets.token_urlsafe(32)
            db.execute("UPDATE tasks SET state='running',attempts=attempts+1,updated_at=? WHERE id=?",
                       (now(), task["id"]))
            db.execute("INSERT INTO leases VALUES (?,?,?,?)",
                       (task["id"], worker, digest(token), timestamp+self.lease_seconds))
            event(db, task["id"], worker, "claimed", "running")
            return {"id": task["id"], "request": task["request"],
                    "capability": task["capability"], "token": token,
                    "lease_seconds": self.lease_seconds}

    def _lease(self, db, worker, task_id, token):
        row = db.execute("SELECT * FROM leases WHERE task_id=?", (task_id,)).fetchone()
        if (not row or row["worker_id"] != worker or row["expires"] <= self.clock()
                or not hmac.compare_digest(row["token_hash"], digest(token))):
            raise Conflict("Lease missing, expired or invalid")
        return row

    def renew(self, worker, task_id, token):
        with self.store.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._lease(db, worker, task_id, token)
            expiry = self.clock()+self.lease_seconds
            db.execute("UPDATE leases SET expires=? WHERE task_id=?", (expiry, task_id))
            return {"lease_seconds": self.lease_seconds}

    def finish(self, worker, task_id, token, state, payload):
        if state not in ("succeeded", "failed"):
            raise ValueError("Invalid completion state")
        with self.store.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            receipt = db.execute("SELECT * FROM receipts WHERE task_id=?", (task_id,)).fetchone()
            if receipt and receipt["worker_id"] == worker and hmac.compare_digest(
                    receipt["token_hash"], digest(token)):
                if (receipt["state"], receipt["payload"]) == (state, payload):
                    return {"state": state, "replayed": True}
                raise Conflict("Completion receipt conflict")
            self._lease(db, worker, task_id, token)
            result, error = (payload, None) if state == "succeeded" else (None, payload)
            db.execute("UPDATE tasks SET state=?,result=?,error=?,updated_at=? WHERE id=?",
                       (state, result, error, now(), task_id))
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?)",
                       (task_id, worker, digest(token), state, payload))
            db.execute("DELETE FROM leases WHERE task_id=?", (task_id,))
            event(db, task_id, worker, "completed", state)
        LOG.info("Task %s completed: %s", task_id, state)
        return {"state": state, "replayed": False}
