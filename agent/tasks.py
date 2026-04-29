import getpass
import json
import platform
import socket
import subprocess
import time
from typing import Any


MAX_OUTPUT_CHARS = 12000
MAX_SLEEP_SECONDS = 30


def _trim(output: str) -> str:
    if len(output) <= MAX_OUTPUT_CHARS:
        return output
    return output[:MAX_OUTPUT_CHARS] + "\n[output truncated by lab agent]"


def _run_process(argv: list[str]) -> str:
    completed = subprocess.run(
        argv,
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    output = completed.stdout.strip()
    error = completed.stderr.strip()
    if completed.returncode != 0 and error:
        output = f"{output}\n{error}".strip()
    return _trim(output)


def task_whoami(_: dict[str, Any]) -> str:
    return getpass.getuser()


def task_hostname(_: dict[str, Any]) -> str:
    return socket.gethostname()


def task_ipconfig(_: dict[str, Any]) -> str:
    if platform.system().lower().startswith("win"):
        return _run_process(["ipconfig"])
    return "ipconfig is only available on Windows agents"


def task_ifconfig(_: dict[str, Any]) -> str:
    if platform.system().lower().startswith("win"):
        return "ifconfig is intended for Linux agents"
    try:
        return _run_process(["ifconfig"])
    except FileNotFoundError:
        return _run_process(["ip", "addr"])


def task_echo(args: dict[str, Any]) -> str:
    return str(args.get("text", "test"))[:200]


def task_sleep(args: dict[str, Any]) -> str:
    seconds = int(args.get("seconds", 5))
    seconds = max(1, min(seconds, MAX_SLEEP_SECONDS))
    time.sleep(seconds)
    return f"slept for {seconds} seconds"


def task_collect_system_info(_: dict[str, Any]) -> str:
    info = {
        "hostname": socket.gethostname(),
        "username": getpass.getuser(),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "processor": platform.processor(),
    }
    return json.dumps(info, indent=2)


TASK_HANDLERS = {
    "whoami": task_whoami,
    "hostname": task_hostname,
    "ipconfig": task_ipconfig,
    "ifconfig": task_ifconfig,
    "echo": task_echo,
    "sleep": task_sleep,
    "collect_system_info": task_collect_system_info,
}


def execute_task(task: dict[str, Any]) -> tuple[str, str, str]:
    task_type = task.get("task_type")
    handler = TASK_HANDLERS.get(task_type)
    if not handler:
        return "failed", "", f"Task type is not allowlisted: {task_type}"

    try:
        output = handler(task.get("args") or {})
        return "completed", output, ""
    except Exception as exc:
        return "failed", "", f"{type(exc).__name__}: {exc}"
