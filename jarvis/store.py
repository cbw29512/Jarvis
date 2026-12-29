"""SQLite task store: connections are short-lived and writes transactional."""
import logging
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .schema import DDL, VERSION

LOG = logging.getLogger(__name__)


class Conflict(Exception):
    """An idempotency key was reused for a different request."""


def now():
    return datetime.now(timezone.utc).isoformat()


class TaskStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        # Context management closes connections even when an operation fails.
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            try:
                yield db
            except Exception:
                db.rollback()
                raise

    def initialize(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, VERSION):
                raise RuntimeError("Unsupported database schema version")
            if version == 0 and db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' LIMIT 1"
            ).fetchone():
                raise RuntimeError("Refusing unrecognized existing database")
            if version == VERSION:
                # Do not alter an unrelated database simply because user_version
                # happens to equal ours. Check the authoritative table signatures.
                expected = {
                    "tasks": "id owner idempotency_key request priority capability state attempts result error created_at updated_at",
                    "task_events": "event_id task_id timestamp actor action outcome",
                    "workers": "id capabilities available last_seen ram_free_mib gpu_free_mib",
                    "leases": "task_id worker_id token_hash expires",
                    "receipts": "task_id worker_id token_hash state payload",
                    "documents": "id owner title source version checksum text created_at",
                    "documents_fts": "doc_id title text",
                }
                for table, columns in expected.items():
                    found = [row["name"] for row in db.execute(f"PRAGMA table_info({table})")]
                    if found != columns.split():
                        raise RuntimeError("Refusing unrecognized database table signature")
            if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise RuntimeError("Cannot enable WAL")
            with db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    for statement in DDL:
                        db.execute(statement)
                    db.execute(f"PRAGMA user_version={VERSION}")

    def ping(self):
        with self.connect() as db:
            db.execute("SELECT 1 FROM tasks LIMIT 1").fetchone()

    def submit(self, owner, key, request, priority, capability='reasoning'):
        # The immediate lock serializes concurrent duplicate submissions.
        with self.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM tasks WHERE owner=? AND idempotency_key=?",
                (owner, key),
            ).fetchone()
            if row is not None:
                if (row["request"], row["priority"], row["capability"]) != (request, priority, capability):
                    raise Conflict("Idempotency key already used")
                return dict(row), False
            task_id, timestamp = str(uuid4()), now()
            db.execute(
                """INSERT INTO tasks (id,owner,idempotency_key,request,priority,capability,state,created_at,updated_at) VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?)""",
                (task_id, owner, key, request, priority, capability, timestamp, timestamp),
            )
            db.execute(
                """INSERT INTO task_events
                   (task_id, timestamp, actor, action, outcome)
                   VALUES (?, ?, ?, 'submitted', 'queued')""",
                (task_id, timestamp, owner),
            )
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        # Log IDs only, after commit, not user prompts or credentials.
        LOG.info("Task submitted: %s", task_id)
        return dict(row), True

    def get(self, owner, task_id):
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE owner=? AND id=?", (owner, task_id)
            ).fetchone()
            return dict(row) if row else None

    def list(self, owner, limit):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                """SELECT * FROM tasks WHERE owner=?
                   ORDER BY priority DESC, created_at, id LIMIT ?""",
                (owner, limit),
            )]

    def events(self, owner, task_id):
        with self.connect() as db:
            if not db.execute(
                "SELECT 1 FROM tasks WHERE id=? AND owner=?", (task_id, owner)
            ).fetchone():
                return None
            return [dict(row) for row in db.execute(
                "SELECT * FROM task_events WHERE task_id=? ORDER BY event_id",
                (task_id,),
            )]
