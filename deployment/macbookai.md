# Gate 4: MacBookAI — expert / production continuity

Existing Python 3.9+ is sufficient for the stdlib worker. Keep current Magnitude
runtime, selected 95B model, creative services, launch agents and active renders
unchanged. Stage and verify offline; no model load or bridge call.
After coordinator transport and previous host gates, test.echo with a separate
credential. Independently inspect the actually installed local ACP bridge and
prove a no-tools/read-only reasoning mode and bounded contract. Only then
consider a harmless real reasoning benchmark when no render is active. If the
bridge cannot enforce tool-free operation, stop; do not rely on a prompt alone.
Production adapters still require the original pipeline source, authorized paths,
separate idempotency and artifact quality checks; never duplicate or retire it.
Rollback: stop only the new foreground worker; no existing LaunchAgent changes.
