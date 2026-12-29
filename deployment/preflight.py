"""Verify a staged package offline. Never install, run models or change services."""
import argparse
import hashlib
import json
import logging
import platform
import shutil
import socket
import sys
from pathlib import Path

LOG = logging.getLogger(__name__)


def verify(root, expected_role=None):
    root = Path(root).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    role = manifest["role"]
    if expected_role and role != expected_role:
        raise ValueError("Package role differs from expected role")
    declared = set(manifest["files"])
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
              and p.name != "manifest.json"}
    if actual != declared:
        raise ValueError("Package file list differs from manifest")
    for name, digest in manifest["files"].items():
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("Unsafe manifest file")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Package checksum mismatch: " + name)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True,
                        choices=["nucbox", "windows", "laptopai", "macbookai"])
    parser.add_argument("--verify-only", action="store_true",
                        help="Verify archive contents without requiring target OS")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        root = Path(__file__).resolve().parent
        manifest = verify(root, args.role)
        if not args.verify_only:
            if platform.system() != manifest["system"] or sys.version_info < (3, 9):
                raise ValueError("Target OS or interpreter mismatch; stop for review")
        # Read-only tool discovery; a missing prerequisite is visible, never installed.
        checks = {tool: bool(shutil.which(tool)) for tool in manifest["tools"]}
        print(json.dumps({"role": manifest["role"], "release": manifest["version"],
                          "source_revision": manifest["source_revision"],
                          "verified_files": len(manifest["files"]), "os": platform.system(),
                          "python": platform.python_version(), "tools_present": checks,
                          "status": "VERIFIED_STAGED_ONLY; no service or model changes"}, indent=2))
        if not args.verify_only and not all(checks.values()):
            raise RuntimeError("Missing expected tool; no installation attempted")
    except Exception as exc:
        LOG.error("Preflight stopped: %s", str(exc))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
