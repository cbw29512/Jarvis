# Gate 2: Windows — engineering / vision

Inventory recorded RTX 4060 Ti 8 GB, not 16 GB. No Docker dependency is introduced
for the worker. Use the installed Python; record version and GPU availability.
Confirm existing model runtime, current jobs and no port/process collisions.
Stage in a new dedicated path and run offline preflight; do not load a model.
After coordinator and transport gates: qualify test.echo through a new scoped
credential. Separately review the installed small vision model and memory floor,
then test a synthetic text request and approved local image only when idle.
Current implementation produces model drafts, not actual repository test evidence;
no arbitrary shell, source changes, installs or production deploys.
Rollback: terminate only the new foreground worker; preserve existing software.
