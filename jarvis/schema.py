"""Predeployment schema v2. No production Penny tables are accessed."""
VERSION = 2
DDL = (
    """CREATE TABLE tasks (
      id TEXT PRIMARY KEY, owner TEXT NOT NULL, idempotency_key TEXT NOT NULL,
      request TEXT NOT NULL, priority INTEGER NOT NULL CHECK(priority BETWEEN 0 AND 9),
      capability TEXT NOT NULL,
      state TEXT NOT NULL CHECK(state IN ('queued','running','succeeded','failed','cancelled')),
      attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
      result TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
      UNIQUE(owner, idempotency_key)
    )""",
    """CREATE TABLE task_events (
      event_id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES tasks(id),
      timestamp TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, outcome TEXT NOT NULL
    )""",
    """CREATE TABLE workers (
      id TEXT PRIMARY KEY, capabilities TEXT NOT NULL,
      available INTEGER NOT NULL CHECK(available IN (0,1)),
      last_seen REAL NOT NULL, ram_free_mib INTEGER, gpu_free_mib INTEGER
    )""",
    """CREATE TABLE leases (
      task_id TEXT PRIMARY KEY REFERENCES tasks(id),
      worker_id TEXT NOT NULL REFERENCES workers(id),
      token_hash TEXT NOT NULL, expires REAL NOT NULL
    )""",
    """CREATE TABLE receipts (
      task_id TEXT PRIMARY KEY REFERENCES tasks(id),
      worker_id TEXT NOT NULL, token_hash TEXT NOT NULL,
      state TEXT NOT NULL, payload TEXT NOT NULL
    )""",
    """CREATE TABLE documents (
      id TEXT PRIMARY KEY, owner TEXT NOT NULL,
      title TEXT NOT NULL, source TEXT NOT NULL, version TEXT NOT NULL,
      checksum TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL,
      UNIQUE(owner, source, version, checksum)
    )""",
    "CREATE VIRTUAL TABLE documents_fts USING fts5(doc_id UNINDEXED, title, text)",
    "CREATE INDEX events_task ON task_events(task_id, event_id)",
    "CREATE INDEX tasks_owner_order ON tasks(owner, priority DESC, created_at, id)",
    "CREATE INDEX tasks_claim ON tasks(state, capability, priority DESC, created_at, id)",
    "CREATE UNIQUE INDEX one_active_lease_per_worker ON leases(worker_id)",
)
