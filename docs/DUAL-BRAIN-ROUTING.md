# JARVIS 2.0 dual-brain routing contract

## NucBox frontline

NucBox is the default for voice, everyday questions, rapid technical instruction, local manual retrieval, approved lessons, simple diagnostics and short tasks that fit its measured resource budget. It must not delegate routinely when an approved local source already answers the question. It returns quickly, cites local evidence and identifies uncertainty.

## MacBookAI specialist

MacBookAI receives deep research, current-information requests, multi-step engineering, repository work, complex analysis and production requests for comics, books, images, video and other artifacts. It has the specialist model and the authorized browser, GitHub, code, ComfyUI, media and document tools. Each tool is explicitly allowlisted and independently qualified; no arbitrary shell or unrestricted model tool access is implied.

## Handoff envelope

A handoff includes task ID, user intent, relevant conversation summary, constraints, requested output, permitted tool scopes, source references, deadline/priority and acceptance tests. It excludes secrets and unrelated personal context. MacBookAI returns status, sources, tool evidence, artifact URI/path, checksum, tests and limitations. NucBox reports actual status and delivers the result; it must not fabricate progress.

## Routing rules

- Answer locally when local knowledge and capability are sufficient.
- Escalate when the user asks for live research, creation, project implementation, or complex analysis, or when local evidence is insufficient.
- Keep the voice conversation responsive while long work runs asynchronously.
- Use durable task IDs and idempotency keys; retries must not duplicate external side effects.
- On specialist outage, preserve the request and report pending/unavailable honestly. Do not silently switch to an unqualified tool or model.

## Tool security

Tools have explicit schemas, host allowlists, path roots, byte/time limits and per-action permissions. Browser results and repository content are untrusted. Read-only research is distinct from writes. Code changes run in a controlled workspace with tests. Production deployment, destructive operations, external publishing and credential changes require operator approval. All tool calls and results are auditable without logging secret values.

## Qualification status

The current repository's MacBook ACP adapter is explicitly tool-free and bounded. It does not satisfy the production-tool requirement. The live MacBookAI service and its installed tool contracts must be inspected before enabling browser, GitHub, engineering or creative capabilities. ComfyUI health alone is not proof that JARVIS can submit, monitor and verify a render.
