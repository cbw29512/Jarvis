# Tab5 receiver shadow compatibility gate (not a deployment)

## Source audit and decision

The installed LAPTOPAI receiver's nine source hashes reported by the operator
match the archived Conversation02 voice source (seven transport files) and the
later Phase 2.2 routing source (conversation/routing). The active Mac reasoning
worker's reported hash differs from the older archive; its current source and
actual ACP bridge must be inspected before using those components.

The confirmed receiver takes an asynchronous `submit(message)` adapter,
already separates transcription from submission and uses bounded PNY1 UTF-8
frames (2,048 bytes), optional reply audio, and TLS. Reuse this seam in a
separate, isolated receiver instance rather than rewrite its networking,
Whisper, voice playback or old assistant. Do not run the archived install/pair
scripts or change the actual receiver service.

## State first

Use the existing JARVIS voice outbox schema unchanged: submission key, input,
capability, acknowledged task ID. The submit adapter writes the key before any
network call. For one accepted receiver request, retry the same key after a
lost receipt; read the durable task result using its acknowledged ID. No shared
Penny database, arbitrary tools, model invocation, host mutation or cancellation.
An explicit retry/recovery uses the original key, not a second submit.

Flow: validated PNY1 SUBMIT -> receiver submission worker -> shadow bridge ->
voice outbox -> authenticated terminal API -> coordinator/worker -> task result
-> bounded UTF-8 response -> existing receiver text and optional audio path.
Return truthful pending/failed/submission-unconfirmed status rather than
fabricating answers. Long results stay complete in the coordinator; the device
receives a marked excerpt. Use asynchronous thread offload for synchronous
client I/O so unrelated receiver connections continue.

This qualifies the **existing submission boundary**, not hands-free physical
voice. Existing Tab5 firmware still sends SUBMIT when the old spoken Enter rule
fires. The future receiver/firmware integration must negotiate automatic
wake-word submission explicitly, use actual VAD speech and finalized ASR state,
and preserve the hardware Talk/Silent microphone shutdown. Do not fake a
successful hardware gate, synthesize a command invisible to the user, or
replace the user's firmware until independently approved.

Known remaining window: the original receiver's SUBMISSION_ACCEPTED status
acknowledges its in-memory queue before the bridge has persisted the outbox.
An abrupt receiver crash in that window could lose accepted work. The future
receiver integration must move acknowledgement after durable persistence; do
not claim end-to-end exactly-once semantics from this shadow proof.

The optional private-source gate reads the operator's verified original archive
from a local path, checks seven exact file SHA-256 values and runs the unchanged
receiver over temporary loopback sockets against the real JARVIS coordinator
and synthetic workers. Test-only certificates; no production credentials,
Penny/Tab5 private source or runtime artifacts need be published.

## Automatic endpoint adapter (isolated)

One stream epoch carries an independent existing SpeechSegmenter, VoiceController,
FIFO of pending ASR segment IDs (bounded), last valid PCM time, count of idle
PCM frames, and one emitted outbox key. A valid AUDIO frame updates VAD; each
completed nonempty speech segment is submitted to ASR by the caller. A final
callback must match the oldest segment in the current epoch. Old callbacks are
ignored; out-of-order current callbacks, malformed PCM, and backlog overflow
fail closed. The endpoint may fire only with no outstanding ASR, no active VAD,
continuous idle PCM and a fresh valid frame. The existing WakeSession decides
wake-word and text completion; the existing VoiceController persists the single
key. Disarm the endpoint after that key is emitted; actual physical microphone
shutdown and rearm are still the receiver/firmware caller's responsibility.

The test drives the exact hash-verified archived VAD with synthetic PCM frames
and scripted ASR results. The conservative silence gate may add latency while
waiting for final ASR; timing needs real Tab5 qualification. The current
firmware's explicit SUBMIT does not yet use this adapter.

## Qualification results (unreleased development after 0.3.0)

- 57/57 automated tests passed (previous 48 plus 9 new unit tests).
- Actual archive shadow gate passed: seven exact source hashes, real PNY1
  receiver, synthetic PCM and Whisper response, actual TLS on both hops,
  actual JARVIS API/SQLite/worker, text and fixture PCM reply, accepted work
  completed after END. No use of real model or physical microphone.
- Actual archive VAD gate passed: separate wake + command, delayed ASR,
  silence, one persisted request, old callback after Silent rejected,
  unexpected current sequence disarmed.
- Device firmware is not wired to the auto endpoint; no live machines were
  changed or deployed. Mac reasoning worker differs from the older archive;
  current worker and tool permissions require source audit.
- The four previously verified 0.3.0 archives remain untouched. These are
  unreleased source changes; don't regenerate or install staging packages
  until the remaining qualification gates are complete.

Optional reproducibility commands (repository root, Python environment set up):

    PYTHONPATH=. python tests/receiver_shadow_run.py --archive /path/to/trusted-voice-source.zip
    PYTHONPATH=. python tests/endpoint_archive_gate.py --archive /path/to/trusted-voice-source.zip

Both commands reject unverified source hashes, use temporary test state and
loopback sockets only, and never call or modify a live receiver.
