"""Additive learning schema; existing task/knowledge schema remains untouched."""
DDL = (
    """CREATE TABLE IF NOT EXISTS learning_sources (
      id TEXT PRIMARY KEY, owner TEXT NOT NULL,
      source_type TEXT NOT NULL CHECK(source_type IN ('manual','standard','repository','vendor_doc','web','correction')),
      title TEXT NOT NULL, uri TEXT NOT NULL, version TEXT NOT NULL,
      license TEXT NOT NULL, checksum TEXT NOT NULL,
      scope TEXT NOT NULL CHECK(scope IN ('nucbox','macbookai','shared')),
      status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected','retired')),
      review_note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, reviewed_at TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS learning_lessons (
      id TEXT PRIMARY KEY, owner TEXT NOT NULL,
      source_id TEXT NOT NULL REFERENCES learning_sources(id),
      title TEXT NOT NULL, subject TEXT NOT NULL, topic TEXT NOT NULL,
      level TEXT NOT NULL CHECK(level IN ('foundation','professional','advanced','expert')),
      content TEXT NOT NULL, checksum TEXT NOT NULL, version TEXT NOT NULL,
      scope TEXT NOT NULL CHECK(scope IN ('nucbox','macbookai','shared')),
      status TEXT NOT NULL CHECK(status IN ('draft','approved','rejected','retired')),
      review_note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, reviewed_at TEXT,
      UNIQUE(owner,source_id,checksum,version)
    )""",
    "CREATE VIRTUAL TABLE IF NOT EXISTS learning_lessons_fts USING fts5(lesson_id UNINDEXED,title,subject,topic,content)",
    """CREATE TABLE IF NOT EXISTS learning_assessments (
      id TEXT PRIMARY KEY, lesson_id TEXT NOT NULL REFERENCES learning_lessons(id),
      agent_id TEXT NOT NULL CHECK(agent_id IN ('nucbox','macbookai')),
      model TEXT NOT NULL, assessment_type TEXT NOT NULL CHECK(assessment_type IN ('written','practical','teach_back')),
      score REAL NOT NULL CHECK(score >= 0), max_score REAL NOT NULL CHECK(max_score > 0),
      passed INTEGER NOT NULL CHECK(passed IN (0,1)), evidence TEXT NOT NULL, created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS learning_sources_scope_status ON learning_sources(scope,status)",
    "CREATE INDEX IF NOT EXISTS learning_lessons_scope_status ON learning_lessons(scope,status)",
    "CREATE INDEX IF NOT EXISTS learning_assessments_lesson_agent ON learning_assessments(lesson_id,agent_id)",
)
