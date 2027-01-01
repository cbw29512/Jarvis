# JARVIS 2.0 live-host source audit

Date: 2027-01-01  
Evidence: operator-supplied NucBox K10 and MacBookAI source archives. Archive SHA-256 values were verified after upload.

- NucBox: `fd946e43c584354652245dfd901818899bdb161a22c3f6de8eef914537054f1d`
- MacBookAI: `4da96973250b031e1ecb228776e5d0a559dd8704c615679da98a3c19d0db5fcf`

This is a source audit, not a deployment or full inventory.

## NucBox findings

1. The live Tab5 gateway is running from the JARVIS Stage 11 workspace, but imports its FastAPI authorization, live voice, segmented voice, Kokoro and transcription modules from the retired Pocket application tree. It dynamically imports `ask-jarvis.py` from the JARVIS workspace. Runtime ownership is therefore split.
2. The gateway uses the old Pocket application virtual environment and TLS certificate/key paths in its systemd unit. These must be migrated into JARVIS-owned runtime and certificate paths before the retired tree can be removed.
3. The captured Ollama `/api/ps` response shows only `jarvis-voice:12b` resident, with an actual context window of 8,192 tokens. Model metadata advertises a larger maximum, but that is not the active context. The production inference call path and `num_ctx` setting were not included in the archive.
4. The captured `conversation_prompt.py` rejects user messages longer than 800 characters. The gateway also raises the ASR frame limit to 480,000 frames. At 16 kHz mono, this is a 30-second ceiling. These are separate constraints; the precise capture-side endpointing behavior still requires firmware and ASR adapter evidence.
5. `kb2_grounding.py` imports `kb2_retrieve.lookup`, but the retrieval implementation was not included in the archive. The current local manual library must remain intact and be inspected before any retrieval migration.
6. Specialist voice dispatch has a durable local outbox and pinned TLS client. The archive does not contain every dispatch worker/relay module or the Mac specialist server contract.

## MacBookAI findings

1. The specialist LaunchAgent is running, but the supplied source contains only `mac_service.py`. Its imported `jarvis.jobs`, `jarvis.http_service` and `jarvis.provider` packages were not supplied. Model preflight, inference, request schema, job persistence, cancellation and tool permissions therefore cannot yet be qualified.
2. At diagnostic capture, Ollama `/api/ps` reported no resident model. ComfyUI 0.47.0 was healthy on loopback with an MPS device. This does not prove that JARVIS specialist inference is available or that ComfyUI is integrated with it.
3. The ComfyUI MCP source is still named and located as Penny: package `penny_comfy_mcp`, MCP server name `Penny ComfyUI Bridge`, launch path `~/Penny/comfy-mcp`, output path `~/Penny/ComfyUI/output`, and image prefix `Penny_`.
4. The current ComfyUI bridge exposes status, checkpoint listing, queue status, SDXL image generation, job status/wait and recent-image listing. It does not currently expose a qualified video-generation pipeline or a complete comic/book production workflow.
5. The ComfyUI bridge contains broad `except Exception` handlers, has no bounded HTTP response-body read, accepts its base URL from an environment variable without an explicit loopback allowlist, and does not yet demonstrate tool-level authorization from the specialist. These are hardening requirements before connecting it to the MacBookAI agent.
6. The ComfyUI job database contains 3 jobs and 13 job events in the supplied archive. Its contents were not read. Preserve it for migration/audit; do not delete it during rebranding.
7. The archive does not include the MCP host configuration or the launch configuration that starts the running MCP processes. The process ancestry and active configuration must be captured before cutover.

## Required migration approach

- Extract the minimum required legacy voice modules into a JARVIS-owned package, preserve their source hashes and behavior, and test the current Tab5 protocol before replacing imports.
- Move the JARVIS gateway to a JARVIS-owned virtual environment and certificate location. Keep the previous service, venv and certificates until equivalence and rollback pass.
- Remove the 800-character request cap only after validating the entire voice request pipeline and model context budget. Raise the ASR recording limit only after a physical Tab5 long-utterance test.
- Keep KB2 source/version/edition metadata and existing index unchanged while adding approved lesson retrieval. Never merge or rebuild the knowledge DB blindly.
- Extract the ComfyUI bridge into a JARVIS-owned package and path, preserve its job ledger, replace Penny branding and output prefixes, add bounded HTTP, path, schema and tool authorization, and test the same known-good workflow.
- Qualify the MacBookAI provider and model request path before enabling the ComfyUI tools. Tools must be explicit allowlisted capabilities, not arbitrary shell or unrestricted MCP access.
- Preserve the running ComfyUI installation and models while moving ownership. No destructive removal of `~/Penny` until all dependent processes, launch agents, configuration files, output paths, databases and rollback requirements have been reconciled.

## Evidence still required

### NucBox
- `ask-jarvis.py`, `jarvis_dispatch_v2/local_reason.py`, all `jarvis_dispatch_v2/*.py`, and `kb2_retrieve.py` plus its direct local imports.
- The exact Python modules imported from the retired Pocket `app/` package by the live gateway, plus their direct local dependencies.
- The systemd units for the gateway and specialist outbox relay (no credential values).

### MacBookAI
- The complete sanitized `specialist-dispatch-v1/jarvis/` Python package and dependency manifest.
- The active ComfyUI MCP host configuration and process ancestry, with all credentials redacted.
- The ComfyUI project launcher, package dependency versions, and current ComfyUI root/output directory inventory.
- The launch agent or parent-app configuration that starts the specialist and ComfyUI MCP servers.

No production service, database, model residency, certificate, firmware, or legacy directory was changed by this audit.
