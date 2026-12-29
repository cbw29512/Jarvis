# Gate 1: NucBox — coordinator only

1. Start with a read-only baseline of NeverEnding RPG service, latest state,
   browser kiosk, current GPU/model residency and existing ports. Record the
   current game turn and verify expected progression without changing the world.
2. Confirm Docker daemon is already installed/running, target port 28491 is free,
   and the proposed project/volume name does not exist or conflict.
3. Review Docker image build and dependency availability in isolation before
   approving any container. Project is jarvis03-qualification, loopback port
   28491, 0.5 CPU, 256 MiB memory, own volume, no GPU, no worker grants.
   Do not call Ollama on this machine during qualification.
4. Only after approval: build and validate image; start only the new coordinator;
   check /health and dashboard, persistence and restart *of JARVIS only*.
5. Compare baseline; stop immediately if the RPG or kiosk changes unexpectedly.
   Rollback is stopping/removing only the new JARVIS container after recording its
   state; retain its volume. Never use global prune or compose down -v.
6. A separate approved gate establishes test-only grants and a loopback mTLS
   gateway, using a dedicated CA and distinct actor keys. Existing SSH tunnels
   can be evaluated without exposing HTTP to LAN. No new port exposure here.
