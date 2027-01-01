"""Role contracts are conservative, with no inferred model or production grants."""
from .models import ACP, Ollama
from .operations import RPGHealth, ReferenceLookup, echo

# A role only advertises explicitly configured adapters; coordinator grants
# are independently enforced. Resource thresholds are machine-specific.
ROLES = {
    "nucbox": {"capabilities": {"conversation", "operations.health", "research", "test.echo"}, "system": "Linux"},
    "windows": {"capabilities": {"engineering", "vision", "test.echo"}, "system": "Windows"},
    "laptopai": {"capabilities": {"conversation", "test.echo"}, "system": "Linux"},
    "macbookai": {"capabilities": {"reasoning", "research", "creative_story", "test.echo"}, "system": "Darwin"},
}


def adapters_for(role, config, client=None):
    if role not in ROLES or not isinstance(config, dict):
        raise ValueError("Invalid role or adapter config")
    allowed = ROLES[role]["capabilities"]
    if not config or not config.keys() <= allowed:
        raise ValueError("Role capability is not permitted")
    adapters = {}
    for cap, settings in config.items():
        if not isinstance(settings, dict):
            raise ValueError("Adapter configuration must be an object")
        if cap == "test.echo" and not settings:
            adapters[cap] = echo
        elif cap == "research" and not settings and client is not None:
            adapters[cap] = ReferenceLookup(client)
        elif cap == "operations.health" and set(settings) == {"port"}:
            adapters[cap] = RPGHealth(settings["port"])
        elif cap in ("conversation", "engineering", "vision"):
            if not settings.keys() <= {"model", "port", "image_root", "role", "num_ctx", "num_predict"}:
                raise ValueError("Invalid local model settings")
            model_settings = dict(settings)
            model_settings.setdefault("role", "nucbox" if role == "nucbox" else "technical")
            if role == "nucbox":
                model_settings.setdefault("knowledge_client", client)
            model = Ollama(**model_settings)
            adapters[cap] = model.vision if cap == "vision" else model.respond
        elif cap in ("reasoning", "creative_story"):
            if not settings.keys() <= {"token_file", "port", "tool_free"}:
                raise ValueError("Invalid ACP settings")
            adapters[cap] = ACP(**settings).respond
        else:
            raise ValueError("Unsupported adapter settings")
    return adapters
