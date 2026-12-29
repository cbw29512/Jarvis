"""Static, separately scoped local credentials; no authentication bypass."""
import hmac
import re
from dataclasses import dataclass
from .contracts import CAPABILITIES


@dataclass(frozen=True)
class Grant:
    token: str
    capabilities: frozenset[str]
    min_ram_mib: int = 0
    min_gpu_mib: int = 0


def valid_token(token):
    return isinstance(token, str) and all(33 <= ord(c) <= 126 for c in token) and 32 <= len(token) <= 128


def matches(supplied, expected):
    return hmac.compare_digest(supplied.encode("utf-8"), expected.encode("ascii"))


def parse_grants(operator_token, config):
    if not valid_token(operator_token):
        raise ValueError("A locally generated ASCII operator token is required")
    if not isinstance(config, dict):
        raise ValueError("Worker configuration must be an object")
    grants, seen = {}, {operator_token}
    for worker, value in config.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", worker) or not isinstance(value, dict):
            raise ValueError("Invalid worker configuration")
        if set(value) - {"token", "capabilities", "min_ram_mib", "min_gpu_mib"}:
            raise ValueError("Unknown worker configuration field")
        token = value.get("token")
        caps = value.get("capabilities")
        if not valid_token(token) or token in seen:
            raise ValueError("Worker credentials must be valid and unique")
        if not isinstance(caps, list) or not caps or not all(
                isinstance(cap, str) and cap in CAPABILITIES for cap in caps):
            raise ValueError("Invalid approved capabilities")
        ram, gpu = value.get("min_ram_mib", 0), value.get("min_gpu_mib", 0)
        if type(ram) is not int or type(gpu) is not int or min(ram, gpu) < 0:
            raise ValueError("Invalid resource floors")
        seen.add(token)
        grants[worker] = Grant(token, frozenset(caps), ram, gpu)
    return grants
