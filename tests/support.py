"""Loopback-only integration fixtures using real servers and temporary certificates."""
import contextlib
import socket
import subprocess
import threading
import time
from pathlib import Path
import uvicorn


@contextlib.contextmanager
def serve_app(app):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.02)
        if not server.started:
            raise RuntimeError("Fixture API did not start")
        yield sock.getsockname()[1]
    finally:
        server.should_exit = True
        thread.join(10)
        sock.close()
        if thread.is_alive():
            raise RuntimeError("Fixture API did not stop")


def make_certs(root, actors):
    """Generate new test-only CA/keys, not reused private credentials."""
    root = Path(root)
    def cmd(*args):
        subprocess.run(["openssl", *args], cwd=root, check=True,
                       capture_output=True, timeout=15)
    cmd("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key",
        "-out", "ca.pem", "-subj", "/CN=Qualification CA", "-days", "1")
    dirs = {}
    for name in ["server", *actors]:
        folder = root / name
        folder.mkdir()
        prefix = "server" if name == "server" else "worker"
        (folder / "ca.pem").write_bytes((root / "ca.pem").read_bytes())
        ext = root / "ext"
        ext.write_text("subjectAltName=DNS:jarvis.test\nextendedKeyUsage=serverAuth\n"
                       if name == "server" else "extendedKeyUsage=clientAuth\n")
        key = str(folder / (prefix + ".key"))
        csr = str(folder / "request.csr")
        cert = str(folder / (prefix + ".pem"))
        cmd("req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", key,
            "-out", csr, "-subj", "/CN=" + name)
        cmd("x509", "-req", "-in", csr, "-CA", "ca.pem", "-CAkey", "ca.key",
            "-CAcreateserial", "-out", cert, "-days", "1", "-extfile", str(ext))
        dirs[name] = folder
    return dirs


@contextlib.contextmanager
def running_server(server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
        if thread.is_alive():
            raise RuntimeError("Fixture server did not stop")
