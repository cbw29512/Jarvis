"""Read-only NucBox migration inventory. Emits one sanitized JSON document.

Schema:
  schema, observed_at, host, services[], listeners[], containers[],
  gpu, ollama, source_files[], project_roots[], errors[].

This script does not stop/start services, read environment variables, read
credentials, open databases, inspect personal files, or modify the host.
"""
import hashlib
import json
import logging
import os
from pathlib import Path
import platform
import re
import subprocess
import time

LOG = logging.getLogger("jarvis.migration.audit")
HOME = Path.home()
ROOTS = [
    HOME / "JARVIS",
    HOME / ".local/share/pockets-screen",
    HOME / ".local/share/penny-command-center",
    HOME / "Penny",
    HOME / "Pocket1-Retired-20261109-082325",
]
KNOWN_FILES = [
    HOME / "JARVIS/experiments/stage11/jarvis-tab5-gateway.py",
    HOME / "JARVIS/experiments/stage11/jarvis_speech_pipeline.py",
    HOME / ".local/share/pockets-screen/server.py",
    HOME / ".local/share/pockets-screen/telemetry.py",
    HOME / ".local/share/penny-command-center/studio/dashboard_recovery.py",
]
SERVICE_PATTERN = re.compile(r"(jarvis|penny|pockets|pocketai|hermes|little-brother)", re.I)


def command(args, timeout=8):
    """Run a fixed argv without a shell; return bounded stdout or an error."""
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=timeout, check=False
        )
        if result.returncode:
            return None, f"{args[0]} exit={result.returncode}"
        return result.stdout[:200_000], None
    except (OSError, subprocess.TimeoutExpired) as exc:
        LOG.warning("Probe failed for %s: %s", args[0], type(exc).__name__)
        return None, type(exc).__name__


def services(scope):
    args = ["systemctl"]
    if scope == "user":
        args.append("--user")
    args += ["list-units", "--all", "--no-legend", "--plain"]
    output, error = command(args)
    rows = []
    if output:
        for line in output.splitlines():
            fields = line.split(None, 4)
            if len(fields) >= 4 and SERVICE_PATTERN.search(fields[0]):
                detail, detail_error = command(
                    ["systemctl"] + (["--user"] if scope == "user" else [])
                    + ["show", fields[0], "-p", "ActiveState", "-p",
                       "SubState", "-p", "FragmentPath", "-p", "MainPID",
                       "-p", "UnitFileState"], timeout=4
                )
                rows.append({
                    "scope": scope, "unit": fields[0],
                    "load": fields[1], "active": fields[2],
                    "sub": fields[3],
                    "properties": detail.splitlines() if detail else [],
                    "probe_error": detail_error,
                })
    return rows, error


def file_record(path):
    try:
        stat = path.stat()
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return {"path": str(path), "bytes": stat.st_size,
                "mtime": stat.st_mtime, "sha256": digest.hexdigest()}
    except OSError as exc:
        LOG.warning("File metadata failed for %s: %s", path, type(exc).__name__)
        return {"path": str(path), "error": type(exc).__name__}


def main():
    errors = []
    user_services, err = services("user")
    if err:
        errors.append("user services: " + err)
    system_services, err = services("system")
    if err:
        errors.append("system services: " + err)

    sockets, err = command(["ss", "-ltnH"])
    if err:
        errors.append("listeners: " + err)

    docker, err = command([
        "docker", "ps", "--format",
        "{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}"
    ])
    if err:
        errors.append("docker: " + err)

    gpu, err = command([
        "nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,"
        "memory.total,temperature.gpu,power.draw", "--format=csv,noheader"
    ])
    if err:
        errors.append("gpu: " + err)

    ollama, err = command(["ollama", "ps"])
    if err:
        errors.append("ollama: " + err)

    files = [file_record(p) for p in KNOWN_FILES if p.is_file()]
    roots = []
    for path in ROOTS:
        try:
            if path.exists():
                roots.append({"path": str(path), "directory": path.is_dir()})
        except OSError as exc:
            errors.append(f"root metadata {path.name}: {type(exc).__name__}")

    result = {
        "schema": 1,
        "observed_at": time.time(),
        "host": {"hostname": platform.node(), "system": platform.system(),
                 "release": platform.release(), "python": platform.python_version(),
                 "home": str(HOME)},
        "services": user_services + system_services,
        "listeners": sockets.splitlines() if sockets else [],
        "containers": docker.splitlines() if docker else [],
        "gpu": gpu.strip() if gpu else None,
        "ollama": ollama.strip() if ollama else None,
        "source_files": files,
        "project_roots": roots,
        "errors": errors,
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    try:
        main()
    except Exception:
        LOG.exception("Read-only migration inventory failed")
        raise SystemExit(1)
