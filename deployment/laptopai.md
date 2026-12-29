# Gate 3: LAPTOPAI — voice / conversation

Existing voice and queue services remain running; do not change their routes,
supervisors, firmware or model. Stage and run offline package verification.
After coordinator transport qualification, prove test.echo. Review the exact
currently installed receiver/ASR protocol and supervisor, compare its hashes
with the archived working release, and identify its real microphone start/stop
and finalized transcription callbacks. Connect VoiceController in shadow mode
first, using a separate voice outbox. Confirm actual physical mic shutdown,
wake word, endpointing, visible progress and no spoken enter; retain Tab5 rollback
image. The existing local installed conversation model is the first candidate,
not loaded by this release. No Tab5 flash or receiver restart until approval.
Rollback: disconnect only the shadow adapter, leave original receiver untouched.
