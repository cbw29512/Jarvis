"""Build four deterministic, inert deployment archives. No host access."""
import argparse
import hashlib
import json
import logging
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger(__name__)
ROLES = {
    "nucbox": ("Linux", ["docker", "ssh"], "Coordinator + read-only research/operations"),
    "windows": ("Windows", ["ssh", "ollama"], "Engineering and image specialist"),
    "laptopai": ("Linux", ["ssh", "ollama"], "Voice, transcription and fast conversation"),
    "macbookai": ("Darwin", ["ssh"], "Expert reasoning and creative direction"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def payload(role, revision):
    system, tools, description = ROLES[role]
    # Worker machines need only stdlib modules; don't ship the coordinator there.
    shared = ["jarvis/__init__.py", "jarvis/runner.py", "jarvis/wake.py", "jarvis/voice.py"]
    for directory in ("agents", "transport"):
        shared.extend(p.relative_to(ROOT).as_posix() for p in
                      sorted((ROOT / "jarvis" / directory).glob("*.py")))
    if role == "nucbox":
        shared = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "jarvis").rglob("*"))
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]
        shared += ["Dockerfile", "compose.yaml", "requirements.txt", ".dockerignore"]
    shared += ["LICENSE", "docs/qualification-0.3.md", "docs/qualification-results.md"]
    files = {name: (ROOT / name).read_bytes() for name in shared}
    files["preflight.py"] = (ROOT / "deployment/preflight.py").read_bytes()
    files["README.md"] = (f"# JARVIS 0.3.0 — {role}\n\n{description}\n\n"
        f"Source revision: {revision}\n\n"
        "STAGE ONLY. Do not activate, install, restart, flash, replace or migrate existing software.\n"
        "Read the qualification results and role procedure before touching the target.\n\n"
        "Extract into a new, empty, dedicated JARVIS directory (not inside any existing project).\n"
        f"From the extracted directory run: python preflight.py --role {role}\n"
        "Use the target's existing Python 3.9+ (python3 on Linux/macOS). It checks checksums and tool presence only.\n"
        "No services are registered. Do not run the runner with a real model config.\n"
        "Rollback of staging: leave the inert directory untouched or remove only that newly extracted directory.\n"
        "Do not remove or overwrite the live assistant, databases, model files or other projects.\n").encode()
    files["ROLE-PROCEDURE.md"] = (ROOT / "deployment" / (role + ".md")).read_bytes()
    files["worker.example.json"] = json.dumps({
        "role": role, "transport": "tls", "host": "127.0.0.1", "port": 28492,
        "server_name": "jarvis.example.invalid", "cert_dir": "/REPLACE_WITH_NEW_CERT_DIR",
        "token_file": "/REPLACE_WITH_NEW_TOKEN_FILE", "adapters": {"test.echo": {}},
    }, indent=2).encode() + b"\n"
    files["manifest.json"] = json.dumps({"version": "0.3.0", "role": role, "system": system,
        "source_revision": revision, "tools": tools,
        "files": {name: digest(data) for name, data in sorted(files.items())}},
        indent=2, sort_keys=True).encode() + b"\n"
    return files


def build(out, revision):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Provide a full immutable source revision")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for role in ROLES:
        path = out / ("JARVIS-0.3.0-" + role + "-STAGE.zip")
        if path.exists():
            raise FileExistsError("Refusing to replace archive: " + str(path))
        files = payload(role, revision)
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in sorted(files.items()):
                entry = zipfile.ZipInfo(name, date_time=(2026, 12, 28, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = 0o644 << 16
                archive.writestr(entry, data)
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None or set(archive.namelist()) != set(files):
                raise RuntimeError("Archive verification failed")
            if any(archive.read(name) != data for name, data in files.items()):
                raise RuntimeError("Archive byte verification failed")
        LOG.info("%s SHA256 %s", path.name, digest(path.read_bytes()))
        paths.append(path)
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        build(args.out, args.source_revision)
    except Exception:
        LOG.exception("Package build stopped")
        raise SystemExit(1)
