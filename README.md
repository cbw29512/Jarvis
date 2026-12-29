# JARVIS — isolated qualification build 0.2.0

A single local assistant coordinating specialized workers. Existing assistants,
creative tools, model runtimes and other projects remain untouched during
qualification. This is a development build, not a certified deployment.

## Current scope
- CPU-only FastAPI coordinator, SQLite WAL, authenticated task submission and
  durable audit events.
- Worker-scoped credentials, capability restrictions, resource-floor checks,
  heartbeat status, atomic claims and expiring leases. Only reasoning and test
  echo tasks may be automatically reclaimed; expired production tasks fail for
  review. There is no production worker in this release.
- Explicit local source ingestion and FTS5 retrieval with version/checksum and
  source metadata. Source content remains operator-supplied and unverified.
- A pure wake-word/silence state machine for finalized transcriptions. Actual
  microphones, speech detection, Tab5 and ASR integration remain untested.

## Local isolated checks
Use a separate checkout and Python 3.12 virtual environment. Run from the
repository root:

    python -m venv .venv
    .venv/bin/python -m pip install -r requirements-test.txt
    .venv/bin/python -m unittest discover -s tests -v

On Windows use .venv\Scripts\python.exe instead. Tests use temporary databases
and loopback HTTP with synthetic workers. They do not call any AI model.

The Docker definition is staged for a later CPU-only deployment gate. It has
no GPU access, uses a dedicated volume and a loopback port, and defaults to
no worker grants. Docker image build and deployment have not been qualified.
Do not run it on a production host until the deployment gate is approved.

## Next gates
See [architecture and qualification contract](docs/architecture.md).
Keep credentials, model files, private logs, personal data, and local machine
configuration out of this public repository. Do not copy live SQLite files
or change existing services during qualification.
