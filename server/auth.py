import os
from dataclasses import dataclass

from fastapi import Header, HTTPException, Query, status


@dataclass(frozen=True)
class Settings:
    operator_api_key: str
    agent_shared_key: str
    database_path: str
    disable_auth: bool
    active_seconds: int
    stale_seconds: int
    max_task_rows: int


def get_settings() -> Settings:
    return Settings(
        operator_api_key=os.getenv("OPERATOR_API_KEY", "change-me-operator-key"),
        agent_shared_key=os.getenv("AGENT_SHARED_KEY", "change-me-agent-key"),
        database_path=os.getenv("C2_LAB_DB", "./server/c2_lab.sqlite3"),
        disable_auth=os.getenv("C2_LAB_DISABLE_AUTH", "").lower() in {"1", "true", "yes"},
        active_seconds=int(os.getenv("C2_LAB_ACTIVE_SECONDS", "120")),
        stale_seconds=int(os.getenv("C2_LAB_STALE_SECONDS", "900")),
        max_task_rows=int(os.getenv("C2_LAB_MAX_TASK_ROWS", "100")),
    )


def require_operator_key(
    x_operator_key: str | None = Header(default=None),
    api_key: str | None = Query(default=None),
) -> None:
    settings = get_settings()
    if settings.disable_auth:
        return

    expected = settings.operator_api_key
    provided = x_operator_key or api_key
    if not provided or provided != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid operator API key required",
        )


def require_agent_key(x_agent_key: str | None = Header(default=None)) -> None:
    settings = get_settings()
    if settings.disable_auth:
        return

    expected = settings.agent_shared_key
    if not x_agent_key or x_agent_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid agent shared key required",
        )
