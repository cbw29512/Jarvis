"""Read-only outcome accounting for the JARVIS schema-v2 task store."""
import logging
import sqlite3
from collections import Counter
from pathlib import Path

LOG = logging.getLogger(__name__)
STATES = {"queued", "running", "succeeded", "failed", "cancelled"}


def measure(db_path, attestations):
    """Separate worker receipts from externally attested task results.

    This counts supplied attestations; it does not authenticate the verifier.
    """
    if not isinstance(attestations, list):
        raise ValueError("Attestations must be a list")
    reviews = {}
    for record in attestations:
        if not isinstance(record, dict):
            raise ValueError("Invalid attestation")
        task_id = record.get("task_id")
        if not all(isinstance(record.get(k), str) and record[k].strip()
                   for k in ("task_id", "verifier", "evidence")):
            raise ValueError("Missing task ID, verifier, or evidence")
        if record.get("verdict") not in ("pass", "fail"):
            raise ValueError("Invalid verdict")
        if task_id in reviews:
            raise ValueError("Duplicate task attestation")
        reviews[task_id] = record

    path = Path(db_path).resolve()
    try:
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            if db.execute("PRAGMA user_version").fetchone()[0] != 2:
                raise ValueError("Unsupported JARVIS schema")
            tasks = db.execute("SELECT id, state FROM tasks").fetchall()
    except sqlite3.Error:
        LOG.exception("Failed to read JARVIS task store")
        raise

    by_id = {row["id"]: row["state"] for row in tasks}
    counts = Counter(by_id.values())
    if set(counts) - STATES:
        raise ValueError("Unknown task state")
    for task_id in reviews:
        if task_id not in by_id:
            raise ValueError("Attestation references unknown task")
        if by_id[task_id] not in ("succeeded", "failed"):
            raise ValueError("Attestation references non-verifiable task")

    verified = sum(by_id[k] == "succeeded" and r["verdict"] == "pass"
                   for k, r in reviews.items())
    failed_reviews = sum(r["verdict"] == "fail" for r in reviews.values())
    reviewed_successes = sum(by_id[k] == "succeeded" for k in reviews)
    attempted = sum(counts[s] for s in ("succeeded", "failed", "cancelled"))
    return {
        "total_tasks": len(tasks),
        "attempted_terminal": attempted,
        "worker_succeeded": counts["succeeded"],
        "worker_failed": counts["failed"],
        "cancelled": counts["cancelled"],
        "in_progress": counts["queued"] + counts["running"],
        "verified_successes": verified,
        "verified_failures": failed_reviews,
        "unverified_worker_successes": counts["succeeded"] - reviewed_successes,
        "verified_completion_rate_pct": round(100 * verified / attempted, 2)
        if attempted else None,
        "evidence_scope": "externally supplied attestations; not independently authenticated",
    }
