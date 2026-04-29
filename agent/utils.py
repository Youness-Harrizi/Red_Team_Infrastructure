import getpass
import platform
import socket
from pathlib import Path
from uuid import uuid4

import yaml


DEFAULT_CONFIG = {
    "server_url": "http://127.0.0.1:8000",
    "agent_shared_key": "change-me-agent-key",
    "agent_id": "",
    "agent_id_path": "agent/agent_id.txt",
    "label": "training-agent",
    "campaign_id": "default",
    "beacon_interval_seconds": 10,
    "jitter_percent": 20,
    "request_timeout_seconds": 10,
}


def load_config(path: str, overrides: dict | None = None) -> dict:
    config_path = Path(path)
    data = {}
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
    config = {**DEFAULT_CONFIG, **data}
    if overrides:
        config.update({key: value for key, value in overrides.items() if value is not None})
    config["server_url"] = str(config["server_url"]).rstrip("/")
    if not config.get("agent_id"):
        agent_id_path = Path(str(config["agent_id_path"]))
        if agent_id_path.exists():
            config["agent_id"] = agent_id_path.read_text(encoding="utf-8").strip()
        else:
            config["agent_id"] = str(uuid4())
            agent_id_path.parent.mkdir(parents=True, exist_ok=True)
            agent_id_path.write_text(config["agent_id"], encoding="utf-8")
    return config


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def metadata(config: dict) -> dict:
    return {
        "agent_id": config["agent_id"],
        "hostname": socket.gethostname(),
        "username": getpass.getuser(),
        "os": platform.platform(),
        "ip_address": local_ip(),
        "label": config.get("label", ""),
        "campaign_id": config.get("campaign_id", "default"),
        "user_agent": "authorized-c2-lab-agent/1.0",
    }
