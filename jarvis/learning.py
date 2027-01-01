"""Provenance-first shared lessons and evidence-backed competency assessments."""
import hashlib
import logging
import re
from uuid import uuid4
from .store import now
from .learning_schema import DDL

LOG = logging.getLogger(__name__)
SCOPES = {"nucbox", "macbookai", "shared"}
LEVELS = {"foundation", "professional", "advanced", "expert"}
AGENTS = {"nucbox", "macbookai"}
ASSESSMENTS = {"written", "practical", "teach_back"}
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class Learning:
    def __init__(self, store):
        self.store = store

    def initialize(self):
        with self.store.connect() as db, db:
            for statement in DDL:
                db.execute(statement)

    def register_source(self, owner, source_type, title, uri, version, license, checksum, scope):
        kinds = {"manual", "standard", "repository", "vendor_doc", "web", "correction"}
        if source_type not in kinds or scope not in SCOPES or not SHA256.fullmatch(checksum):
            raise ValueError("Invalid source type, scope or SHA-256 checksum")
        values = (title.strip(), uri.strip(), version.strip(), license.strip())
        if not all(values):
            raise ValueError("Source title, URI, version and license are required")
        ident, timestamp = str(uuid4()), now()
        with self.store.connect() as db, db:
            db.execute("""INSERT INTO learning_sources
              (id,owner,source_type,title,uri,version,license,checksum,scope,status,created_at)
              VALUES (?,?,?,?,?,?,?,?,?,'pending',?)""",
              (ident, owner, source_type, *values, checksum, scope, timestamp))
        LOG.info("Learning source registered id=%s scope=%s", ident, scope)
        return {"id": ident, "status": "pending", "scope": scope, "checksum": checksum}

    def review_source(self, owner, source_id, status, note):
        if status not in {"approved", "rejected", "retired"} or len(note.strip()) < 8:
            raise ValueError("Review decision and rationale are required")
        with self.store.connect() as db, db:
            row = db.execute("SELECT license FROM learning_sources WHERE id=? AND owner=?",
                             (source_id, owner)).fetchone()
            if row is None:
                return None
            if status == "approved" and row["license"].lower() in {"unknown", "unverified", ""}:
                raise ValueError("Source license must be verified before approval")
            db.execute("UPDATE learning_sources SET status=?,review_note=?,reviewed_at=? WHERE id=? AND owner=?",
                       (status, note.strip(), now(), source_id, owner))
        return {"id": source_id, "status": status}

    def add_lesson(self, owner, source_id, title, subject, topic, level, content, version):
        if level not in LEVELS or not all(x.strip() for x in (title, subject, topic, content, version)):
            raise ValueError("Lesson fields and expertise level are required")
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        ident, timestamp = str(uuid4()), now()
        with self.store.connect() as db, db:
            source = db.execute("SELECT scope,status FROM learning_sources WHERE id=? AND owner=?",
                                (source_id, owner)).fetchone()
            if source is None or source["status"] != "approved":
                raise ValueError("Lesson requires an approved, licensed source")
            db.execute("""INSERT INTO learning_lessons
              (id,owner,source_id,title,subject,topic,level,content,checksum,version,scope,status,created_at)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,'draft',?)""",
              (ident, owner, source_id, title.strip(), subject.strip(), topic.strip(), level,
               content.strip(), checksum, version.strip(), source["scope"], timestamp))
        return {"id": ident, "status": "draft", "checksum": checksum}

    def review_lesson(self, owner, lesson_id, status, note):
        if status not in {"approved", "rejected", "retired"} or len(note.strip()) < 8:
            raise ValueError("Review decision and rationale are required")
        with self.store.connect() as db, db:
            row = db.execute("""SELECT l.*,s.status AS source_status FROM learning_lessons l
              JOIN learning_sources s ON s.id=l.source_id WHERE l.id=? AND l.owner=?""",
              (lesson_id, owner)).fetchone()
            if row is None:
                return None
            if status == "approved":
                if row["source_status"] != "approved":
                    raise ValueError("Lesson source is no longer approved")
                db.execute("DELETE FROM learning_lessons_fts WHERE lesson_id=?", (lesson_id,))
                db.execute("INSERT INTO learning_lessons_fts VALUES (?,?,?,?,?)",
                           (lesson_id, row["title"], row["subject"], row["topic"], row["content"]))
            db.execute("UPDATE learning_lessons SET status=?,review_note=?,reviewed_at=? WHERE id=? AND owner=?",
                       (status, note.strip(), now(), lesson_id, owner))
        return {"id": lesson_id, "status": status}

    def search(self, owner, query, scope, limit):
        if scope not in SCOPES or not 1 <= limit <= 20:
            raise ValueError("Invalid learning scope or result limit")
        words = re.findall(r"\w+", query, flags=re.UNICODE)[:12]
        if not words:
            return []
        expression = " OR ".join('"' + word.replace('"', '""') + '"' for word in words)
        scopes = ("nucbox", "shared") if scope == "nucbox" else ("macbookai", "shared") if scope == "macbookai" else ("shared",)
        marks = ",".join("?" for _ in scopes)
        with self.store.connect() as db:
            rows = db.execute(f"""SELECT l.id,l.title,l.subject,l.topic,l.level,l.scope,l.version,l.checksum,
              s.title AS source_title,s.uri AS source_uri,s.version AS source_version,s.license,
              snippet(learning_lessons_fts,4,'[',']','...',24) AS excerpt
              FROM learning_lessons_fts f JOIN learning_lessons l ON l.id=f.lesson_id
              JOIN learning_sources s ON s.id=l.source_id
              WHERE learning_lessons_fts MATCH ? AND l.owner=? AND l.status='approved'
              AND s.status='approved' AND l.scope IN ({marks})
              ORDER BY bm25(learning_lessons_fts) LIMIT ?""",
              (expression, owner, *scopes, limit)).fetchall()
            return [dict(row) for row in rows]

    def record_assessment(self, lesson_id, agent_id, model, assessment_type, score, max_score, evidence):
        if agent_id not in AGENTS or not model.strip() or assessment_type not in ASSESSMENTS or not evidence.strip():
            raise ValueError("Assessment requires brain, model, type and evidence")
        if max_score <= 0 or score < 0 or score > max_score:
            raise ValueError("Assessment score is outside its valid range")
        passed, ident = int(score / max_score >= 0.9), str(uuid4())
        with self.store.connect() as db, db:
            if not db.execute("""SELECT 1 FROM learning_lessons l JOIN learning_sources s ON s.id=l.source_id
              WHERE l.id=? AND l.status='approved' AND s.status='approved'""", (lesson_id,)).fetchone():
                raise ValueError("Only approved lessons can be assessed")
            db.execute("INSERT INTO learning_assessments VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (ident, lesson_id, agent_id, model, assessment_type, score, max_score, passed, evidence.strip(), now()))
            rows = db.execute("SELECT agent_id,assessment_type FROM learning_assessments WHERE lesson_id=? AND passed=1",
                              (lesson_id,)).fetchall()
        by_agent = {agent: {row["assessment_type"] for row in rows if row["agent_id"] == agent} for agent in AGENTS}
        return {"id": ident, "passed": bool(passed), "demonstrated_by_both": all(ASSESSMENTS <= by_agent[a] for a in AGENTS)}

    def qualification(self, owner, lesson_id):
        with self.store.connect() as db:
            lesson = db.execute("SELECT id,title,subject,topic,level,status,version,checksum FROM learning_lessons WHERE id=? AND owner=?",
                                (lesson_id, owner)).fetchone()
            if lesson is None:
                return None
            rows = [dict(row) for row in db.execute("""SELECT agent_id,model,assessment_type,score,max_score,
              passed,evidence,created_at FROM learning_assessments WHERE lesson_id=? ORDER BY created_at""", (lesson_id,))]
        by_agent = {agent: {r["assessment_type"] for r in rows if r["agent_id"] == agent and r["passed"]} for agent in AGENTS}
        return {"lesson": dict(lesson), "assessments": rows,
                "required": sorted(ASSESSMENTS),
                "demonstrated_by_both": all(ASSESSMENTS <= by_agent[a] for a in AGENTS)}
