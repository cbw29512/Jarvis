# JARVIS — isolated integration qualification 0.3.0

One local assistant coordinating specialized workers. This is a **staged
qualification candidate**, not a production migration or certification of
physical computers. Existing assistants, creative tools, model runtimes and
other projects remain untouched.

## Scope
- Reuses the 0.2 FastAPI / SQLite coordinator, durable task and audit events,
  capability-scoped workers, resource floors, leases and receipt replay.
- Four role profiles, bounded worker runtime, actor-bound mutual TLS gateway
  for the loopback API, and synthetic four-role concurrency tests.
- Read-only local reference retrieval with source/version/checksum/excerpt,
  explicit unknown, bounded local model adapter contracts, and fixed loopback
  RPG health observation. Real adapters are blocked by the activation gate.
- Finalized-ASR voice adapter with durable submission outbox, generation-safe
  Talk/Silent switching, automatic endpointing, and loopback text dashboard.
  Actual microphone/Tab5 integration is still pending.
- Separate deterministic role packages with manifest-based preflight.

## Isolated tests
From a separate repository checkout, create a Python 3.12 environment and use
the pinned test requirements. OpenSSL CLI is required for disposable TLS tests.

    python -m venv .venv
    .venv/bin/python -m pip install -r requirements-test.txt
    .venv/bin/python -m unittest discover -s tests -v

Windows: use .venv\Scripts\python.exe instead. Tests use temporary databases,
synthetic worker/models and loopback, not live machines or production services.

    python deployment/build_packages.py --out staged --source-revision FULL_COMMIT_SHA

This only writes local ZIP files. It does not install or deploy to any machine.
The staged target gate must be separately approved. Never point this build at
old assistant/RPG databases, reuse existing credentials, change model residency
or expose the loopback API over the network.

Read [architecture](docs/architecture.md), [integration contract](docs/qualification-0.3.md)
and [qualification record](docs/qualification-results.md) before any live test.
Keep credentials, model files, private logs, personal data, and local machine
configuration out of this public repository.
