# Penny → JARVIS Migration Program

Status: **controlled migration in progress**  
Repository: `cbw29512/Jarvis`  
Working branch: `migration/penny-to-jarvis`  
Baseline: `qualification/jarvis-0.2`  
Production cutover: **not authorized or performed**

## 1. Governing decision

JARVIS is Penny evolved. This is a migration of a working assistant platform, not a parallel greenfield rebuild.

The migration must reuse Penny components wherever their behavior is proven and their interfaces can be safely isolated. Replace a component only when a measured deficiency or a JARVIS requirement justifies replacement. Never retire the Penny implementation until the JARVIS replacement has passed equivalent functional tests, endurance checks, and rollback rehearsal.

The public repository contains sanitized source, contracts, tests, and deployment documentation only. Never commit credentials, private logs, model weights, personal data, device certificates, local host configuration, or production databases.

## 2. Target system responsibilities

| Host / device | Primary responsibility | Migration rule |
|---|---|---|
| MacBookAI | **JARVIS big brain**: expert reasoning, specialist knowledge, complex planning and production-quality review | Reuse the existing Penny/Mac worker and its model/runtime stack. Verify a tool-free, bounded reasoning interface before connecting it to JARVIS. Preserve creative/render workloads. |
| NucBox K10 | Always-on coordinator, durable state, local services, operations dashboard, monitoring, local model/fallback | Reuse Penny service supervision, telemetry, recovery, and local model infrastructure. Keep JARVIS API and state isolated. Protect NeverEnding RPG and its data. |
| LAPTOPAI | Voice/ASR specialist and existing audio inference endpoint | Reuse the existing Whisper/ASR service and encrypted tunnel. Verify its exact API contract and latency before routing live voice. |
| Windows desktop | Engineering, vision, development and qualification worker | Reuse existing Windows tooling and worker infrastructure. Do not assume GPU capacity beyond the verified RTX 4060 Ti 8 GB. |
| M5Stack Tab5 | Physical voice terminal: Jarvis wake word, automatic end-of-speech submission, spoken response, Talk/Silent | Reuse the proven Penny receiver, display, audio and transport components behind a JARVIS adapter. No firmware flash until shadow and hardware gates pass. |

The MacBookAI is the primary high-capability reasoning system. The NucBox Qwen model is a local supporting/fallback model and coordinator resource, not a competing identity or a reason to duplicate the reasoning stack.

## 3. Reuse-first component register

The component register is maintained in `penny-component-register.csv`. Each item must have an owner, source path, current evidence, target JARVIS interface, qualification test, rollback, and disposition.

Initial known reuse candidates:

- Penny voice capture, Whisper client, speech segmentation, transport protocol, receiver and Mac bridge.
- Penny service supervision, timers, telemetry, incident collection, dashboard/kiosk and recovery logic.
- Existing model runtimes and worker processes on MacBookAI, LAPTOPAI, Windows and NucBox.
- Existing durable task/receipt, SQLite, knowledge-ingestion and audit foundations in JARVIS 0.3/Stage 11.
- Existing Tab5 display/audio implementation and receiver behavior.
- Existing Penny command-center operational knowledge and test fixtures, after sanitization.

Do not copy a whole retired application tree into JARVIS. Extract the smallest reusable module behind a documented adapter, retain source provenance and checksums, and test behavioral equivalence.

## 4. Current evidence snapshot (2026-12-30)

This is a point-in-time record of command output supplied during the current migration. It is not a claim that all components are production-qualified.

### NucBox / JARVIS

- JARVIS Tab5 trial service was observed active as a transient user service, running Uvicorn on a private host interface and dedicated trial port.
- Its process working directory was the JARVIS Stage 11 workspace, but its Python module and virtual environment were loaded from the retired Pocket application at the archived Pocket application tree. This is a migration defect: source ownership and runtime ownership are split.
- The gateway used TLS certificate/key files under the retired Pocket application tree. Do not delete or move these until a JARVIS-owned certificate migration is designed and verified.
- JARVIS ASR tunnel was observed active, forwarding NucBox loopback port 18882 to LAPTOPAI the LAPTOPAI ASR service. ASR `/health` returned HTTP 200; the exact inference route still needs contract verification.
- Kokoro container `jarvis-tts-trial` was observed running on loopback port 18880 with a 2 GiB memory limit and 6 CPU allocation. Sequential audio generation worked, but response WAV headers declared an invalid oversized data length (0xffffffff). Actual PCM was measurable from the returned bytes. The production adapter must normalize/validate audio length and enforce bounded synthesis time.
- Kokoro measured synthesis latency for the supplied samples: 1.281 s for 2.173 s audio, 4.044 s for 7.641 s audio, and 5.989 s for 11.007 s audio. These are three sequential observations, not a statistically qualified benchmark.
- Ollama reported `qwen4:35b-a3b-q4_K_M-64k`, 56.4B parameter family, 65,536 context, approximately 24 GB model size and 58%/42% CPU/GPU placement. NucBox GPU telemetry showed about 14,996 MiB / 16,311 MiB VRAM in use, with the Ollama process owning almost all of it. Do not load additional GPU models until resource headroom is measured.
- Stage 11.11 verified-learning source had 33 passing tests in the supplied run, including negative tests rejecting malformed/unverified evidence. Its learning database contained one document. Stage 11.12 and candidate learning/state directories exist, but their status must be independently reconciled before selection.
- The read-only NucBox audit completed with zero collection errors. It found both Stage 10 shadow and Stage 10.2 registry services in a failed state while their timers remained active. This requires read-only inspection of recent unit results and timer history; do not assume a oneshot failure is harmless or restart either service yet.
- The audit found the PocketAI API process active although its unit file state is disabled, and its gateway active. Determine what currently owns and supervises these processes before any retirement decision. A disabled unit file does not prove its process is stopped.
- Penny review tunnel and Penny mentor-sync timer were active. Penny backup timer was active; the production-model timer was elapsed. These require ownership and last-run inspection before classification. Do not infer that a timer is currently executing from its enabled state.
- The same audit found the Qwen model resident with roughly 15.0 GiB of 16.3 GiB GPU memory occupied, with the reported workload split between CPU and GPU. Do not load another GPU model or change model residency during migration.
- The audit observed NeverEnding RPG containers, including a preview listener bound beyond loopback. This is existing project infrastructure, not a JARVIS migration target. Preserve it and do not alter network bindings as part of this work.
- Stage 11.24 Operations dashboard was installed at the JARVIS operations-dashboard workspace, release `20261230T040210Z`; its dashboard service was enabled/active and HTTP the loopback dashboard endpoint returned 200. Kiosk activation was explicitly not performed. Keep it that way until preview approval and display-unit conflict review.
- NeverEnding RPG containers and services were observed running. They are protected and out of scope for this migration.

### Tab5

- The live JARVIS trial gateway is reachable over TLS/TCP, but this does not prove a physical Tab5 session, microphone operation, wake detection, speaker output, or Talk/Silent hardware behavior.
- Existing firmware candidates and archived Penny voice components exist in Stage 11 workspaces. Their exact commit/source relationship and flash qualification must be reconciled before use.
- No Tab5 firmware flash is authorized by this manifest.

### MacBookAI

- NucBox could reach the MacBookAI private LAN address by ping and had an SSH local-forward process targeting that host.
- SSH reachability does not prove the JARVIS specialist API, model availability, or tool-restricted reasoning behavior. Those require independent endpoint and real-model qualification.
- Existing Mac creative/render workloads must remain untouched.

## 5. Migration blockers to resolve first

1. **Split gateway ownership:** JARVIS gateway code runs from the JARVIS experiment directory but imports/executes through the retired Pocket virtual environment and legacy application package.
2. **Voice API contract:** identify the exact Whisper inference route and payload, validate real request/response schema, then measure end-to-end ASR latency.
3. **TTS audio framing:** Kokoro returns WAV headers with sentinel/invalid lengths; normalize the RIFF/data chunk length from actual bounded PCM before transport, and test short/long/segmented speech.
4. **MacBookAI big-brain integration:** identify the actual existing Penny worker/bridge, prove tool-free read-only mode, bounded input/output, timeouts, cancellation, health and restart behavior, and run harmless real reasoning benchmarks.
5. **Unified ownership and state:** select one authoritative JARVIS coordinator, task store, knowledge store and audit trail. Import existing knowledge through explicit provenance and checksum; do not merge databases blindly.
6. **Penny service disposition:** classify each legacy unit as required, replaced, intentionally disabled, or unrelated. Do not re-enable disabled watchdog timers or stop active services based only on names.
7. **Tab5 qualification:** prove wake word, silence endpointing, one submission per utterance, response playback, interruption, resume behavior, Talk/Silent physical mic shutdown, and recovery after network loss.

## 6. Required migration workflow

For every component:

1. Inventory the live service/process, source tree, owner, config, ports, dependencies, data paths, logs and restart policy.
2. Capture read-only baseline and checksums. Record secrets only as presence/absence; never copy secret values into the manifest.
3. Identify the existing Penny implementation and its behavioral contract.
4. Build an isolated JARVIS adapter or extracted module. Keep files under 150 lines where practical; split larger modules by responsibility.
5. Add tests for normal behavior, malformed input, timeout, unavailable worker, cancellation, duplicate requests, restart and rollback.
6. Compare old Penny behavior against the JARVIS candidate using the same fixtures and measurable acceptance thresholds.
7. Shadow-test without changing live routing.
8. Deploy one reversible change on one computer at a time, only after that host's gate passes.
9. Verify functional output, not merely process state or HTTP health.
10. Preserve the previous implementation and rollback instructions until the JARVIS version passes endurance and operator acceptance.

## 7. Ordered execution gates

| Gate | Deliverable | Acceptance |
|---|---|---|
| M0 — Inventory | Complete component register, source map, checksums, dependency graph and service ownership | Every discovered component has evidence and a disposition; unknowns remain explicitly unknown |
| M1 — NucBox foundation | JARVIS-owned coordinator, state, operations dashboard and monitoring adapters | Restart, persistence, resource floors and NeverEnding RPG isolation pass |
| M2 — MacBookAI big brain | Penny Mac worker behind JARVIS specialist adapter | Real model response, no-tools mode, bounded contracts, measured latency, cancellation and restart pass |
| M3 — LAPTOPAI voice | Reused ASR service behind a verified JARVIS voice adapter | Real audio request/response and latency pass; tunnel recovery pass |
| M4 — TTS and speech delivery | Reused Kokoro with corrected bounded WAV framing and segmented playback | Short, medium, long, cancellation and network interruption tests pass |
| M5 — Windows worker | Engineering/vision worker with isolated credentials and capabilities | Real harmless task, artifact verification, timeout and recovery pass |
| M6 — Tab5 | JARVIS firmware/receiver integration | Physical wake, capture, submit, speech, stop/silent and reconnect pass |
| M7 — Unified shadow | All workers coordinated by one JARVIS identity and durable task/memory/audit layer | Multi-host end-to-end tests and overnight endurance pass |
| M8 — Controlled cutover | One host/service at a time | Functional equivalence, rollback rehearsal, observation window and operator approval |
| M9 — Penny retirement | Retire only superseded components | No remaining dependency, data preserved, rollback window expired |

No later gate can be marked complete based solely on an earlier isolated test. No production cutover, service retirement, firmware flash, credential rotation, model residency change or database migration is implied by creating this plan.

## 8. Definition of Done

Penny has been converted to JARVIS only when:

- JARVIS is the single user-facing assistant identity across voice, dashboard and worker tasks.
- MacBookAI is the primary high-capability reasoning brain.
- NucBox is the persistent always-on coordinator and local fallback, with protected RPG services.
- LAPTOPAI provides the qualified ASR/voice specialist capability.
- Windows provides qualified engineering/vision capability.
- Tab5 provides reliable physical voice interaction, including immediate Talk/Silent microphone shutdown.
- Memory and learning are source-grounded, provenance-preserving, evaluated and rollback-safe.
- Monitoring detects failures, gathers evidence, and only performs authorized, verified, reversible repairs.
- All migrated capabilities pass functional equivalence, failure-injection, recovery and endurance tests.
- Every remaining Penny service is either demonstrably required, unrelated, or safely retired after replacement.
- No NeverEnding RPG data or other unrelated project is disrupted.

**Current status: M0 started, not complete.** The available evidence is sufficient to identify major blockers, but not to claim a complete inventory of all Penny installations.
