# JARVIS 2.0 live-host source audit — dependency pass 2

Date: 2027-01-01  
Evidence: operator-supplied NucBox and MacBookAI dependency archives. Both SHA-256 values match the hashes printed by the hosts.

- NucBox: `373f1d421d89aa7b17bc129663becf65056a92c8aa302714c6825f59c495aab7`
- MacBookAI: `b9212d1666f3bfb272a5d689562a1a648096b14b643dcfa32496cda583537632`

No production machine was modified by this audit.

## NucBox: confirmed execution and migration dependencies

### Live service coupling

Both `jarvis-tab5-trial.service` and `jarvis-specialist-outbox-v2.service` use the Python interpreter under:

`~/Pocket1-Retired-20261109-082325/pocket-ai-companion/.venv/bin/python`

The Tab5 service also reads TLS certificate and private-key files from that retired application tree. The services must be moved to a JARVIS-owned virtual environment and JARVIS-owned certificate paths before removing the legacy tree. Keep current service files, credentials, certificates and interpreter until the replacement is qualified and rollback is verified.

Captured interpreter: Python 3.14.4. Installed runtime packages include FastAPI 0.162.2, Pydantic 2.14.3, Uvicorn 0.54.0, HTTPX 0.28.1 and python-dotenv 1.2.4. This is evidence for the current interpreter only, not a complete dependency lock for the new package.

### Routing limitations

`jarvis_dispatch_v2/routing.py` explicitly returns `research_blocked` and `render_blocked` for live internet research and creative rendering. Its MacBookAI specialist prompt explicitly says text reasoning only and tells the model never to claim browsing or rendering. Therefore the current durable job queue is a text-only reasoning channel. Do not simply remove these blocks: first implement and authorize the relevant tools on MacBookAI, then add capability-aware routing and result evidence.

The NucBox outbox uses pinned TLS and stable UUID job identities. Preserve these contracts when adding capabilities.

### Local model path

`local_reason.py` uses Ollama model `jarvis-voice:12b`, with `keep_alive=-1`. Its payload does not set `num_ctx`, and the captured live Ollama process listing reported active context 8,192. The model metadata's larger maximum is not the active context. The conversation prompt's 800-character limit is a separate application limit. Any change must be tested against the full prompt assembly, model memory and Tab5 request flow; do not merely increase the metadata maximum.

### Knowledge path

`kb2_retrieve.py` is a read-only SQLite FTS5 retrieval function with source revision, license, authority, source path, hash and catalog provenance. It filters optional domain and edition, returns bounded excerpts, and has a 250 ms query budget. The live schema includes:
- `sources`: origin, revision, license, authority, path, SHA-256.
- `passages`: FTS5 content with source and line locators.
- `kb2_catalog`: source JSON, raw hash, archive/index state, locator and passage count.

The database itself and its actual contents were not included. Preserve it read-only and do not migrate/rebuild it without a separately verified backup and content-level audit.

### Speech pipeline

The supplied speech pipeline preserves all words in segmentation and fails rather than silently truncating after a bounded phrase budget. It has a process-local exact-text cache and a single-worker prefetch path. Keep its transport behavior while fixing the separate capture-side interruption/endpointing problem.

## MacBookAI: confirmed specialist limitations

### Model execution dependencies missing

The specialist provider imports `model_api` and `profiles` as top-level modules. Those modules were not included in the archive. The provider checks the installed base and alias for Q8_0 quantization, verifies the system prompt and context capacity, checks for unrelated resident models, and then invokes the model API with a 300-second generation timeout. However, with `model_api.py` and `profiles.py` missing, the actual Ollama API payload, model alias configuration, context setting, keep-alive behavior and preflight logic cannot yet be independently audited.

The captured `/api/ps` response is `{"models":[]}`: no model was resident at the time of collection. The provider's call to `generate` passes the literal `"2m"` in the seventh positional argument; because the imported `model_api.py` implementation is missing, the meaning of that argument (including whether it is Ollama keep-alive) cannot yet be confirmed. The preflight function checks model inventory and profile metadata but does not itself load or retain the model. This snapshot therefore does not qualify live inference readiness or 24/7 model residency.

### Tool execution and security boundary

The MacBookAI HTTPS API explicitly exposes only authenticated health, job submission and job status. Its job schema is exactly `{id,prompt}`. There is no tool invocation endpoint, no browser/research action, no GitHub action, and no ComfyUI action in this specialist service. Do not expose arbitrary shell or generic MCP invocation as a shortcut.

The API has TLS 1.2 minimum, bearer-token authentication, request-size limits, bounded concurrent connections and a persistent SQLite job ledger. These are useful foundations to preserve.

### Penny runtime still active

The captured launchd inventory contains active Penny-labelled services:
- `com.penny.whisper-server`
- `com.penny.reasoning-worker`
- `com.penny.acp-bridge`
- `ai.penny.review-server`
- `ai.penny.big-brother-watchdog`
- `com.penny.tab5-direct`

The ComfyUI MCP process runs from `~/Penny/comfy-mcp/.venv` as package `penny_comfy_mcp`, and ComfyUI itself runs from `~/Penny/ComfyUI`. These are live dependencies, not just stale names. Do not unload or delete them until their responsibilities, data stores, ports, parent process, tool permissions and replacements have been identified and verified.

The MCP processes are launched under a Hermes parent process. The captured process ancestry includes a long generated Hermes runtime command. The active MCP host configuration was not captured in a readable form.

### Creative stack

ComfyUI is healthy on loopback and occupies approximately 7 GB on disk. Its model and output directories must be preserved during ownership migration. The specialist API does not currently call it. Video generation and a multi-step comic/book workflow are not yet qualified.

## Exact missing evidence required to finish integration

### MacBookAI
1. The actual `model_api.py` and `profiles.py` imported by `jarvis/provider.py`, plus direct imports required by those modules.
2. The MCP host configuration that launches the Penny ComfyUI bridge, with tokens and secrets redacted but server names, commands, arguments, paths and environment variable names preserved.
3. The complete ComfyUI bridge package source and its dependency manifest.
4. The launch configuration/process contract for each active Penny-labelled launchd service, including ports and state paths, with secret values redacted.

### NucBox
1. The live gateway's exact `app.*` import list and source dependencies are present in the archive; the current service unit and installed package versions are captured.
2. The actual KB2 database file and full library contents are intentionally not in the source archive. For a source inventory, provide only a read-only manifest of indexed source metadata and file hashes; do not upload confidential manuals or the DB unless requested.

## Next engineering sequence

1. Build JARVIS-owned NucBox runtime package and venv; preserve protocol, auth, TLS, transcription, playback, memory and KB2 behavior; add parity tests.
2. Implement a typed, allowlisted MacBookAI capability broker with separate permissions for web research, GitHub read/write, ComfyUI image/video workflows and local file operations. Each action must have bounded inputs, timeouts, audit evidence and explicit confirmation for destructive/external writes.
3. Integrate the specialist provider with those capability tools only after inspecting the missing model API/profile files.
4. Rebrand and relocate the ComfyUI bridge and its durable job state to JARVIS-owned paths; preserve ComfyUI models, custom nodes, output and database.
5. Migrate each Penny-labelled service by function, not by blind renaming. Keep a rollback path until each replacement passes functional and endurance tests.
6. Only then remove old launch services and the Penny/Pocket paths.

The current archive set is enough to prove the routing blocks and the major ownership split, but it is not enough to safely enable tools or remove legacy services.
