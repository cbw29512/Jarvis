"""Explicit, foreground-only host roles. Nothing installs or starts on import."""
import argparse
import json
import logging
from pathlib import Path
import platform
import threading

from .agents.profiles import ROLES, adapters_for
from .agents.probe import probe
from .agents.runtime import Agent
from .transport.gateway import Gateway
from .transport.http import Loopback
from .transport.operations import LocalClient
from .transport.tls import TLSClient, context

LOG = logging.getLogger(__name__)


def read_config(path):
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError("Config must be an object")
    return data


def client_for(conf, actor):
    # Credential files are operator-created and never part of release archives.
    token = Path(conf["token_file"]).read_text().strip()
    if not token.isascii() or not 32 <= len(token) <= 128:
        raise ValueError("Credential unavailable")
    if conf.get("transport") == "local":
        return LocalClient(Loopback(conf["url"]), actor, token)
    if conf.get("transport") == "tls":
        return TLSClient(context(conf["cert_dir"]), conf["host"], conf["port"],
                         conf["server_name"], actor, token)
    raise ValueError("Unsupported transport")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["preflight", "worker", "gateway", "submit", "status"])
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--activate", action="store_true")
    parser.add_argument("--request")
    parser.add_argument("--capability", default="conversation")
    parser.add_argument("--key")
    parser.add_argument("--id")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        conf = read_config(args.config)
        if args.mode == "gateway":
            if not args.activate:
                raise ValueError("Gateway requires explicit activation")
            host = conf.get("bind", "127.0.0.1")
            if host != "127.0.0.1":
                raise ValueError("LAN gateway is blocked until the host qualification gate")
            with Gateway((host, conf["port"]), context(conf["cert_dir"], server=True),
                         Loopback(conf["upstream"]), conf["peers"]) as server:
                server.serve_forever()
        elif args.mode in ("submit", "status"):
            client = client_for(conf, "terminal")
            if args.mode == "submit":
                if not args.key or not args.request:
                    raise ValueError("Provide an explicit idempotency key and request")
                result = client.call("submit", body={"idempotency_key": args.key,
                    "request": args.request, "capability": args.capability})
            else:
                if not args.id:
                    raise ValueError("Provide the acknowledged task ID")
                result = {"task": client.call("task", id=args.id),
                          "events": client.call("events", id=args.id)}
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            role = conf["role"]
            if platform.system() != ROLES[role]["system"]:
                raise ValueError("Host OS does not match package role")
            client = client_for(conf, role)
            adapters = adapters_for(role, conf["adapters"], client)
            gpu = role == "windows" and any(cap != "test.echo" for cap in adapters)
            capacity = probe(gpu)
            if args.mode == "preflight":
                print(json.dumps({"role": role, "adapters": sorted(adapters),
                                  "capacity": capacity,
                                  "status": "CONFIG_VALID_ONLY; no network or model calls"}))
                return
            if not args.activate:
                raise ValueError("Worker requires explicit activation")
            # Real model/operations adapters remain blocked at this software gate.
            # The next approved host gate may unlock each individually with evidence.
            if set(adapters) != {"test.echo"}:
                raise ValueError("Only synthetic work is enabled in this qualification release")
            Agent(client, adapters, lambda: probe(gpu)).serve(threading.Event())
    except KeyboardInterrupt:
        LOG.info("Foreground JARVIS process stopped")
    except Exception as exc:
        LOG.error("JARVIS command refused or failed: %s", type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
