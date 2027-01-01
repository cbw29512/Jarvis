# JARVIS 2.0

One assistant identity, two specialized AI brains, one shared learning and task system.

## Machine roles

- **NucBox K10 — JARVIS Frontline (14B target):** always-on voice, rapid technical answers, local technical manuals, approved lessons, persistent memory and low-latency retrieval.
- **MacBookAI — JARVIS Specialist (35B Q8):** deep research, internet access, GitHub, software engineering, multi-step project execution and creative production including comics, books, images and video.
- **Tab5:** physical voice terminal for wake, capture, response playback and Talk/Silent controls.

NucBox is optimized for fast, source-grounded answers. MacBookAI is the tool-rich research and production workstation. They share approved knowledge and lessons, not identical tools or workloads.

## MVP architecture

The existing FastAPI coordinator, SQLite task store, durable task events, leases/receipts, scoped worker runtime, local FTS knowledge, specialist dispatch, voice outbox, dashboard and qualification tests are the foundation. The MVP extends these components rather than creating a second assistant stack.

Read:
- [JARVIS 2.0 MVP and acceptance gates](docs/JARVIS-2.0-MVP.md)
- [Expert curriculum derived from the operator's projects](docs/EXPERT-CURRICULUM.md)
- [Knowledge, provenance and learning policy](docs/KNOWLEDGE-AND-LEARNING.md)
- [Dual-brain routing contract](docs/DUAL-BRAIN-ROUTING.md)
- [Implementation status and live integration gates](docs/IMPLEMENTATION-STATUS.md)
- [Live-host source audit and migration blockers](docs/LIVE-HOST-SOURCE-AUDIT.md)
- [Second-pass live dependency and tool audit](docs/LIVE-HOST-DEPENDENCY-AUDIT-2.md)
- [Psychology expert curriculum and safety boundaries](docs/PSYCHOLOGY-CURRICULUM.md)

## Expert standard

Both models are instructed to teach with doctoral-level rigor and the practical judgment expected of experienced senior practitioners. This is a quality target, not a claim of human degrees or employment history. Each lesson is source-grounded and reviewed. Both brains must independently pass written, practical and teach-back assessments at 90% or higher before a lesson is marked demonstrated by both.

## Development and tests

Use Python 3.12 and the pinned requirements:

```powershell
python -m venv .venv
.venv\\Scripts\\python.exe -m pip install -r requirements-test.txt
.venv\\Scripts\\python.exe -m unittest discover -s tests -v
```

Linux/macOS: use `.venv/bin/python` instead.

A passing isolated test is not proof of live-host deployment. Production services, model residency, Tab5 firmware, credentials and existing project data remain behind separate host qualification and rollback gates. Never commit secrets, model weights, private logs, personal data, certificates or machine-specific configuration.
