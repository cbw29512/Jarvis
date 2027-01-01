# Verified outcome metrics — JARVIS 2.0

## Objective
Measure externally verified useful outcomes, not worker receipts, synthetic tests or service uptime alone.

## Contract
- JARVIS schema v2 tasks remain unchanged; no live database migration.
- Terminal attempted tasks: succeeded + failed + cancelled.
- Verified success requires a terminal `succeeded` task and a separate `pass` attestation with task ID, verifier and evidence reference.
- A worker's `succeeded` state without an attestation is **unverified**, not a verified outcome.
- Failed attestations count separately. Unknown, duplicate, incomplete and nonterminal attestations must be rejected.
- Verified completion rate = 100 * verified successes / terminal attempted tasks. If no attempts, rate is undefined, not 100%.
- Attestations are externally supplied claims; a future trusted verifier must authenticate evidence before this metric can be used for production certification.

## Qualification
A standalone read-only implementation and five unit tests were prepared and executed separately; integrate the reviewed implementation and tests only after reconciling with the actual production task store and verifier identity contract. No deployment or live system changes are authorized by this document.
