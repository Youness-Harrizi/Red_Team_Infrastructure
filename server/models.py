from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


TaskType = Literal[
    "whoami",
    "hostname",
    "ipconfig",
    "ifconfig",
    "echo",
    "sleep",
    "collect_system_info",
]


TASK_COMMANDS: dict[str, str] = {
    "whoami": "whoami",
    "hostname": "hostname",
    "ipconfig": "ipconfig",
    "ifconfig": "ifconfig",
    "echo": "echo test",
    "sleep": "sleep",
    "collect_system_info": "collect_system_info",
}


class AgentRegistration(BaseModel):
    agent_id: str = Field(default_factory=lambda: str(uuid4()))
    hostname: str
    username: str
    os: str
    ip_address: str
    label: str = ""
    campaign_id: str = "default"
    user_agent: str = "authorized-c2-lab-agent/1.0"


class Heartbeat(BaseModel):
    agent_id: str
    hostname: str | None = None
    ip_address: str | None = None
    status: str = "active"


class CreateTask(BaseModel):
    agent_id: str
    task_type: TaskType
    args: dict[str, Any] = Field(default_factory=dict)


class RunScenario(BaseModel):
    scenario_id: str
    agent_id: str | None = None
    campaign_id: str | None = None
    only_active: bool = False


class TaskResult(BaseModel):
    agent_id: str
    status: Literal["completed", "failed"]
    output: str = ""
    error: str = ""
