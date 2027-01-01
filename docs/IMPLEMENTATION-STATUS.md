# JARVIS 2.0 implementation status

Branch: `feature/jarvis-2.0-dual-brain-expert-mvp`

## Implemented in this candidate branch

- Current dual-brain responsibilities and MVP acceptance gates documented.
- Portfolio-derived expert curriculum and source priority documented.
- Additive learning schema for provenance-registered sources, reviewed lessons and per-brain assessments.
- Authenticated operator routes for source registration/review, lesson creation/review, lesson search and qualification records.
- Authenticated worker route for scope-filtered approved lesson retrieval.
- NucBox model adapter supports local manual retrieval plus approved lesson retrieval.
- NucBox model adapter has a configurable 64K context target with bounded configuration.
- Role-specific expert instruction prompts for NucBox and MacBookAI.
- NucBox conversation capability is represented in the worker profile.
- MacBookAI can retrieve approved shared lessons when its research capability is granted.
- README updated to describe JARVIS 2.0, not the retired assistant identity.

## Not yet qualified

This GitHub repository is an isolated integration candidate. The live production systems use additional Stage 11 and MacBookAI service code that is not contained in this repository. No live deployment or production cutover has occurred from this branch.

### NucBox integration

The live Tab5 gateway currently uses the Stage 11 gateway and KB2 grounding path. The new repository prompt and worker adapters must be reconciled with the actual live `conversation_prompt.py`, `kb2_grounding.py`, and `jarvis-tab5-gateway.py` before changing production behavior. The existing KB2 manual library must remain intact and be inventoried for source/version/license coverage.

### MacBookAI tools

The repository's existing ACP adapter is explicitly tool-free and bounded. It is not the production research/creation toolchain. The live MacBookAI specialist service, its model prompt, ComfyUI integration, MCP servers and browser/GitHub tool configuration must be inspected before adding or enabling tool execution. No arbitrary shell or unqualified MCP tool access is permitted.

### Model and endurance qualification

- NucBox 14B model identifier and 64K context support must be confirmed on the live host before applying the candidate settings.
- MacBookAI 35B Q8 model residency, tool-calling behavior and context must be measured with ComfyUI active.
- The 24/7 services, recovery behavior, physical Tab5 audio and overnight endurance remain separate host gates.

## Safety boundary

No production services, databases, credentials, model residency, firmware, dashboards or NeverEnding RPG services have been changed by this branch. Do not deploy until the full repository regression suite and per-host shadow qualification pass.