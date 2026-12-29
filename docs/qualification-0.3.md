# JARVIS 0.3 — isolated integration candidate

## Definition of done and boundaries

Retain the original 15-point MVP acceptance checklist. This increment is the
software integration gate, not a claim of four-host or production certification.
The deployment packages are staged, inert and reversible. No existing project,
service, GPU model, firmware, launch agent, database or port is replaced.
No remote commands, publishing, arbitrary shell, model installation or production
write is allowed. Retire the old assistant's identity only after equivalence,
backup and a separately approved cutover. Its working creative pipeline remains
the production backend, not a second public assistant.

## Data and state first

Keep schema v2 and the sole coordinator SQLite writer. New capability values
are conversation, engineering, operations.health and test.echo alongside existing
values. No table migration is needed; capability is text. Read-only new
capabilities may retry once on expired lease, while production jobs may not.
Each worker has an externally configured identity, credential, allowed capability,
adapter type, resource floor and one lease. Role profiles declare actual supported
adapters, not a grant to execute arbitrary commands. Worker transitions:
idle -> heartbeat -> claimed -> executing/renewing -> finished -> idle.
A connection loss relinquishes the lease (no stale result), and the scheduler
alone determines retry. A response lost during finish is retried with the same
receipt. Text responses are bounded and are model drafts, not verification.

Wire request: {worker, token, op, fields}; response: {ok, data} or {ok:false,
status,error}. Each TLS peer certificate CN is bound to the configured actor;
CA validation, hostname verification and separate API bearer credentials are
required. Bounded newline-delimited JSON reuses the prior encrypted queue
pattern; the gateway is a narrow translation to the current loopback API.
The gateway cannot execute commands or forward arbitrary paths.
Terminal clients can submit, inspect and read events; not manage credentials.
The operator dashboard remains loopback-only; remote access needs an existing
verified SSH tunnel (or a physically local browser).

Voice state reuses WakeSession. A finalized utterance creates one immutable
submission key before network I/O; retry the same key until a receipt arrives.
Silent clears unfinished speech but never cancels accepted background tasks.
Only final ASR segments are consumed; physical microphone stop/start still
requires the existing receiver/firmware integration. Activity is derived from
persisted queue events, not simulated thinking.

Local operations health is a fixed, operator-configured loopback GET to the RPG
state endpoint; its output records timestamp, observed fields and limitations.
No arbitrary URL, writes, shell, model invocation or inference on NucBox by
default. No direct RPG SQLite access. Local model adapter uses the previously
working Ollama chat message format, explicit installed model and fixed loopback
endpoint. Mac adapter uses the established bounded ACP bridge framing but is
**disabled until that actual bridge is proven tool-free**. There is no production
executor in this increment.

## Machine packaging decision

- NucBox: existing constrained Docker coordinator and separate state volume;
  optional CPU-only read-only health/reference worker and gateway, disabled at stage.
- Windows: engineering drafts and approved local image analysis; actual isolated
  repository patch/test runner and visual quality benchmarks remain a later gate.
- LAPTOPAI: existing qwen2.5:3b local conversational path and finalized speech
  adapter; no new ASR or receiver install, no firmware flash during staging.
- MacBookAI: existing model bridge, no model load/reconfiguration; staged only.
  Require existing interpreter and tool-free endpoint qualification. Preserve
  existing creative work and supervision.
- Tab5 is a terminal, not a fifth compute deployment.

## Reuse audit

Read the upstream branch and all source/tests before changes. Retain task store,
schema, API, lease and knowledge implementation. The preceding assistant's
archived Phase 2.2 conversation/routing and LinkTrial02 worker/wire sources were
reviewed: use their bounded local chat, TLS certificate checks, newline framing,
async lease renewal and reconnect pattern, not their separate task database.
Do not publish prior private packages, hostnames, keys, configurations or logs.
Actual receiver and production pipeline source/working versions must be
obtained and audited before adapting them. Do not introduce a new agent platform
or install unverified external dependencies.

## Logic flow / gates

Synthetic clients submit -> central SQLite -> four scoped worker agents -> real
loopback HTTP and TLS -> results and audited events. Test malformed frames,
wrong certificates/tokens, stale leases, duplicate submissions, failure, restart,
worker concurrency, resource role restrictions, and voice replay.
Only after isolated tests pass: build versioned four role packages with manifest;
validate archive bytes; stage one host at a time after read-only inventory;
record existing-service baseline, test in isolation and compare after.
NucBox first, then Windows, LAPTOPAI, MacBookAI; integrate only once all prior
gates pass. No activation scripts that stop or replace an existing service.

Voice outbox (local to the voice terminal, not the authoritative task store):
submission_key primary key, request, capability, task_id nullable. Insert pending
before first network attempt; persist the coordinator's returned task ID. Only
unacknowledged entries retry, using the exact same key. This is a transport
outbox, not an alternate task queue. Session generation increments at each
Talk/Silent transition; ignore delayed callbacks from an old microphone epoch.
The terminal can inspect accepted tasks while silent.

Local research capability permits read-only retrieval of operator-ingested excerpts via the scoped worker API; missing matches produce explicit unknown. This is not a verified-reference ingestion pipeline.
