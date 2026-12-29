"""Adapter boundary for the existing ASR receiver; no microphone API is invented."""
import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from .wake import WakeSession

LOG = logging.getLogger(__name__)


def route(text):
    """Conservative explicit routing; no model output can enable tools."""
    lower = text.lower().strip()
    if "neverending rpg" in lower and any(word in lower for word in ("health", "status", "check")):
        return "operations.health"
    if lower.startswith("look up "):
        return "research"
    if lower.startswith(("reason carefully", "deep reasoning", "expert analysis")):
        return "reasoning"
    if lower.startswith(("draft code", "engineering analysis")):
        return "engineering"
    return "conversation"


class VoiceOutbox:
    def __init__(self, path):
        self.path = Path(path)
        # Only a dedicated JARVIS path is permitted by deployment procedures.
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables - {"voice_outbox"}:
                raise RuntimeError("Refusing unrelated database")
            db.execute("""CREATE TABLE IF NOT EXISTS voice_outbox (
                submission_key TEXT PRIMARY KEY, request TEXT NOT NULL,
                capability TEXT NOT NULL, task_id TEXT)""")

    def add(self, text):
        key = uuid4().hex
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO voice_outbox VALUES (?,?,?,NULL)", (key, text, route(text)))
        return key

    def lookup(self, key):
        """Load the immutable submission and any acknowledged task ID."""
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM voice_outbox WHERE submission_key=?", (key,)).fetchone()
            if row is None:
                raise KeyError("Unknown voice submission")
            return dict(row)

    def accept(self, key, client):
        # Reuse the persisted key even if the coordinator committed but its
        # response was lost. Acknowledged submissions never get resubmitted.
        row = self.lookup(key)
        if row["task_id"] is not None:
            return row["task_id"]
        result = client.call("submit", body={"idempotency_key": key,
                            "request": row["request"], "capability": row["capability"]})
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise ValueError("Coordinator did not acknowledge task")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""UPDATE voice_outbox SET task_id=?
                          WHERE submission_key=? AND task_id IS NULL""",
                       (result["id"], key))
            saved = db.execute("SELECT task_id FROM voice_outbox WHERE submission_key=?",
                               (key,)).fetchone()[0]
            if saved != result["id"]:
                raise RuntimeError("Coordinator acknowledgement conflict")
        return saved

    def flush(self, client):
        with closing(sqlite3.connect(self.path)) as db:
            pending = db.execute("""SELECT submission_key FROM voice_outbox
                                    WHERE task_id IS NULL ORDER BY rowid""").fetchall()
        accepted = []
        for (key,) in pending:
            try:
                accepted.append(self.accept(key, client))
            except Exception as exc:
                LOG.warning("Voice request pending retry: %s", type(exc).__name__)
                break
        return accepted


class VoiceController:
    """Call from one receiver event loop; flush separately from ASR callbacks."""
    def __init__(self, outbox, start_mic, stop_mic, wake=None):
        self.outbox, self.start_mic, self.stop_mic = outbox, start_mic, stop_mic
        self.wake = wake or WakeSession()
        self.epoch = 0

    def talk(self, enable):
        self.epoch += 1
        # Disable capture-side logic before touching hardware; callback errors
        # remain visible and must not be presented as a successful mic shutdown.
        self.wake.talk(False)
        try:
            if enable:
                self.start_mic(self.epoch)
                self.wake.talk(True)
            else:
                self.stop_mic()
        except Exception as exc:
            LOG.warning("Physical microphone transition failed: %s", type(exc).__name__)
            raise
        return self.epoch

    def speech_started(self, epoch):
        if epoch == self.epoch:
            self.wake.speech_started()

    def speech_ended(self, epoch, timestamp):
        if epoch == self.epoch:
            self.wake.speech_ended(timestamp)

    def final_text(self, epoch, text, timestamp):
        if epoch == self.epoch:
            self.wake.final_text(text, timestamp)

    def tick(self, timestamp):
        request = self.wake.tick(timestamp)
        if request is not None:
            return self.outbox.add(request)
        return None
