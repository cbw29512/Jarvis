# JARVIS replacement plan — staged, no simultaneous cutovers

## Objective and acceptance
JARVIS eventually replaces the standalone personal assistant and reuses proven
voice, model, artwork and publishing components as approved workers. Preserve
existing project data and keep other applications independent. No service
retirement until equivalent functionality and rollback are proven.

## Schema and state (predeployment schema version 2)
The old 0.1 workspace prototype was not deployed. This build rejects unknown
databases, including schema version 1; do not point it at an existing database.
SQLite WAL is owned by the coordinator. Only API calls cross machines.

- tasks: UUID, owner, submission key, request, priority (0–9), capability,
  state, attempts, result/error, created and updated timestamps.
- task_events: monotonic ID, task ID, timestamp, actor, action, outcome.
- workers: ID, approved capabilities, availability, last heartbeat and reported
  free RAM/GPU memory. Credentials are configured outside the database and
  must be distinct from operator credentials.
- leases: task, worker, token digest and expiry. One active lease per worker.
- receipts: task, worker, token digest, outcome and payload for safe replay.
- documents: owner, source, title, version, content checksum, text, timestamp.
- documents_fts: searchable source text and titles.
- Voice session state (in-memory): SILENT, WAITING, CAPTURING. Silence timing
  is a 1.5-second candidate, not a certified real-device threshold.

## Logic flow
Authenticate -> validate -> transactionally enqueue once -> return task ID.
Workers authenticate separately -> report healthy capacity -> check approved
capability -> atomically claim one compatible job -> lease renewals -> finish
with current lease token -> save result and audit event. Safe replays return
the existing receipt. Expired pure reasoning or test jobs may be reclaimed
once; other expired jobs fail and require review. No exactly-once guarantee for
external side effects. Task completion records a worker claim, not proof of
artifact quality. A periodic recovery loop resolves expired leases without
waiting for another worker to claim a task.
While a job is running, the API continues to respond to unrelated submissions.
There is no live model, device, artwork, or other production adapter yet.

Knowledge is explicitly ingested from operator-provided text with a source and
version; full-text results return excerpts and source metadata. It does not
validate truth or automatically consume conversations. No external retrieval.
Wake logic accepts only an initial Jarvis (or Hey Jarvis), waits for finalized
ASR text and silence, emits once, then rearms. Silent drops unfinished capture;
hardware microphone shutdown remains a separate integration requirement.

## Ordered qualification gates
1. **Isolated software:** authenticate, persistence, conflicts, concurrent
   claims, capability restrictions, expired leases, source retrieval, wake
   state transitions, live loopback HTTP with two simulated workers.
2. **Coordinator-only deployment:** verify Docker image, free port and resource
   limits on the intended host; separate volume; no GPU access and no worker
   grants. Verify health, restart recovery and existing-service baselines.
3. **One real read-only worker:** qualified transport and separate credentials;
   benchmark a harmless local model request. Verify error/timeout/recovery
   and responsiveness. No production side effects.
4. **Existing assistant integration:** duplicate/shadow adapter with archived
   test messages; confirm voice and model behavior, no live routing changes.
   Qualify Tab5 wake word and physical microphone shutdown on a test device or
   explicit rollback-capable trial.
5. **Production integration:** individually certify artwork, story, assembly,
   review and other worker adapters with authorized paths, artifact checksums
   and separate side-effect policy. Real output, not solely status.
6. **Migration:** verify old services' functionality and backups, perform one
   reversible cutover, observe health and production, then consider retiring
   standalone assistant services. No reset of other computers or projects.

Do not start a later live gate until the prior gate is accepted. Isolated test
success is not deployment success. Do not expose the initial HTTP API over
the LAN; preserve the established encrypted transport and qualify a secured
cross-host gateway before real remote workers are connected.
