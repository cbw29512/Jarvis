"""Operator-supplied, versioned text with source metadata and FTS retrieval."""
import hashlib
import re
from uuid import uuid4

from .store import now


class Knowledge:
    def __init__(self, store):
        self.store = store

    def add(self, owner, title, source, version, text):
        checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with self.store.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT id,title,source,version,checksum,created_at FROM documents
                   WHERE owner=? AND source=? AND version=? AND checksum=?""",
                (owner, source, version, checksum),
            ).fetchone()
            if row:
                return dict(row), False
            ident, timestamp = str(uuid4()), now()
            db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)",
                       (ident, owner, title, source, version, checksum, text, timestamp))
            db.execute("INSERT INTO documents_fts VALUES (?,?,?)", (ident, title, text))
            return {"id": ident, "title": title, "source": source, "version": version,
                    "checksum": checksum, "created_at": timestamp}, True

    def search(self, owner, query, limit):
        # Treat input as words, not FTS query operators or SQL.
        words = re.findall(r"\w+", query, flags=re.UNICODE)[:16]
        if not words:
            return []
        expression = " AND ".join('"' + word + '"' for word in words)
        with self.store.connect() as db:
            return [dict(row) for row in db.execute(
                """SELECT d.id,d.title,d.source,d.version,d.checksum,
                          snippet(documents_fts,2,'[',']','...',30) AS excerpt
                   FROM documents_fts JOIN documents d ON d.id=documents_fts.doc_id
                   WHERE documents_fts MATCH ? AND d.owner=?
                   ORDER BY bm25(documents_fts) LIMIT ?""",
                (expression, owner, limit),
            )]
