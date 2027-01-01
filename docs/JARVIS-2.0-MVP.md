# JARVIS 2.0 MVP — dual-brain expert assistant

Status: implementation candidate; deployment and live-host qualification remain separate gates.

## Objective

Deliver one JARVIS identity with two deliberately different AI environments:

- **NucBox K10 / 14B frontline:** always-on voice assistant, fast technical answers, local manuals, curated reference retrieval, approved lessons, and concise instruction. It does not need the MacBook's broad toolchain or live-web research for routine answers.
- **MacBookAI / 35B specialist:** deep research, internet access, software engineering, multi-step project work, and creative production (comics, books, images, video). It owns the production tools and returns completed artifacts and evidence.
- **Tab5:** voice terminal; existing receiver and audio behavior are preserved while JARVIS-owned adapters are qualified.

The NucBox reference library is the rapid-answer library. Approved lessons and shared reference material can be synchronized to MacBookAI, but MacBookAI does not depend on NucBox for live web research or creative tools.

## Existing foundation to reuse

Extend the existing FastAPI coordinator, schema-v2 SQLite task store, durable task events, leases/receipts, capability-scoped worker runtime, FTS reference retrieval, specialist dispatch, voice outbox, dashboard and qualification tests. Do not create a second coordinator, task database, voice stack, or model runtime. New learning tables are additive and initialized separately; existing schema-v2 tables and data are not rewritten.

## MVP definition of done

1. NucBox answers supported questions locally and retrieves source excerpts with title, edition/version, checksum and location.
2. NucBox identifies knowledge gaps and hands off complex research or production without blocking ordinary conversation.
3. MacBookAI uses independently qualified, allowlisted web-research, GitHub, engineering and creative tools; each action records tool evidence and artifact checksums.
4. Both brains use role-specific expert instruction contracts and a shared competency framework while retaining different tools and retrieval behavior.
5. Sources carry provenance and licensing; only reviewed sources and lessons become approved learning material.
6. Each lesson has written, practical and teach-back assessments. Each assessment passes at 90% or higher. Both-brain demonstration requires all three types to pass for each brain.
7. Corrections and lessons are versioned and auditable. Model weights are not silently changed by conversation corrections.
8. Cybersecurity covers identity, least privilege, prompt injection, tool authorization, audit, secrets, network boundaries, backups and recovery.
9. Existing Tab5 voice, local TTS, ASR, dashboards and NeverEnding RPG services remain intact until JARVIS-owned replacements pass equivalence and rollback gates.
10. 24/7 operation is qualified with restart recovery, health checks, bounded retries, alerts, backup verification and rollback.

## Out of scope for initial MVP

- Automatic fine-tuning from raw conversations.
- Autonomous destructive changes, credential changes, purchases or public publishing.
- Treating model confidence or self-assessment as certification.
- Duplicate large models or duplicate full reference libraries.
- Claiming human degrees or employment history; the instructor standard describes expected rigor and demonstrated capability.

## Operational gates

1. Isolated software tests and database compatibility.
2. NucBox reference/learning API shadow deployment with a separate database backup.
3. MacBookAI tool inventory and allowlisted tool adapters, each tested independently.
4. NucBox local answer and source-citation qualification.
5. MacBookAI web research and artifact-production qualification.
6. Dual-brain handoff, timeout, offline, duplicate and restart tests.
7. Tab5 physical microphone, endpointing, playback and interruption acceptance.
8. Overnight 24/7 endurance, monitoring and rollback rehearsal.

A passing isolated test is not proof of live deployment. Do not flash firmware, replace production services, alter model residency or delete legacy data as part of a software-only gate.
