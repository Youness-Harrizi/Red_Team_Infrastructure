import argparse
import random
import signal
import sys
import time
from typing import Any

import requests

from tasks import execute_task
from utils import load_config, metadata


running = True


def stop(_: int, __: Any) -> None:
    global running
    running = False


def headers(config: dict) -> dict:
    return {
        "X-Agent-Key": config["agent_shared_key"],
        "User-Agent": "authorized-c2-lab-agent/1.0",
    }


def register(session: requests.Session, config: dict) -> None:
    response = session.post(
        f"{config['server_url']}/api/agent/register",
        json=metadata(config),
        headers=headers(config),
        timeout=config["request_timeout_seconds"],
    )
    response.raise_for_status()


def heartbeat(session: requests.Session, config: dict) -> None:
    meta = metadata(config)
    response = session.post(
        f"{config['server_url']}/api/agent/heartbeat",
        json={
            "agent_id": config["agent_id"],
            "hostname": meta["hostname"],
            "ip_address": meta["ip_address"],
            "status": "active",
        },
        headers=headers(config),
        timeout=config["request_timeout_seconds"],
    )
    response.raise_for_status()


def fetch_tasks(session: requests.Session, config: dict) -> list[dict]:
    response = session.get(
        f"{config['server_url']}/api/agent/{config['agent_id']}/tasks",
        headers=headers(config),
        timeout=config["request_timeout_seconds"],
    )
    response.raise_for_status()
    return response.json().get("tasks", [])


def submit_result(
    session: requests.Session,
    config: dict,
    task_id: str,
    status: str,
    output: str,
    error: str,
) -> None:
    response = session.post(
        f"{config['server_url']}/api/task/{task_id}/result",
        json={
            "agent_id": config["agent_id"],
            "status": status,
            "output": output,
            "error": error,
        },
        headers=headers(config),
        timeout=config["request_timeout_seconds"],
    )
    response.raise_for_status()


def sleep_with_jitter(config: dict) -> None:
    interval = float(config["beacon_interval_seconds"])
    jitter_percent = max(0, float(config.get("jitter_percent", 0)))
    jitter = interval * (jitter_percent / 100.0)
    delay = random.uniform(max(1, interval - jitter), interval + jitter)
    time.sleep(delay)


def run(config_path: str, once: bool, overrides: dict | None = None) -> int:
    config = load_config(config_path, overrides=overrides)
    session = requests.Session()

    print(f"agent_id={config['agent_id']}")
    print(f"server_url={config['server_url']}")

    while running:
        try:
            register(session, config)
            heartbeat(session, config)
            tasks = fetch_tasks(session, config)
            for task in tasks:
                status, output, error = execute_task(task)
                submit_result(session, config, task["task_id"], status, output, error)
        except requests.RequestException as exc:
            print(f"request_error={exc}", file=sys.stderr)
        except Exception as exc:
            print(f"agent_error={type(exc).__name__}: {exc}", file=sys.stderr)

        if once:
            break
        sleep_with_jitter(config)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Authorized C2 lab agent")
    parser.add_argument("--config", default="agent/config.yaml")
    parser.add_argument("--once", action="store_true", help="Run one beacon cycle and exit")
    parser.add_argument("--server-url", help="Override C2 lab server URL, e.g. http://192.168.3.3:8000")
    parser.add_argument("--agent-key", dest="agent_shared_key", help="Override X-Agent-Key shared key")
    parser.add_argument("--agent-id", help="Override agent ID for this run")
    parser.add_argument("--label", help="Override agent label")
    parser.add_argument("--campaign-id", help="Override campaign ID")
    parser.add_argument("--interval", type=float, dest="beacon_interval_seconds", help="Override beacon interval seconds")
    parser.add_argument("--jitter", type=float, dest="jitter_percent", help="Override jitter percent")
    args = parser.parse_args()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    overrides = {
        "server_url": args.server_url,
        "agent_shared_key": args.agent_shared_key,
        "agent_id": args.agent_id,
        "label": args.label,
        "campaign_id": args.campaign_id,
        "beacon_interval_seconds": args.beacon_interval_seconds,
        "jitter_percent": args.jitter_percent,
    }
    return run(args.config, args.once, overrides=overrides)


if __name__ == "__main__":
    raise SystemExit(main())
