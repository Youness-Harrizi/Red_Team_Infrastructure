import json

from fastapi import APIRouter, Depends, HTTPException

from server.auth import require_agent_key
from server.database import db, rows_to_dicts, utc_now
from server.models import AgentRegistration, Heartbeat, TaskResult

router = APIRouter(prefix="/api", tags=["agent"], dependencies=[Depends(require_agent_key)])


@router.post("/agent/register")
def register_agent(agent: AgentRegistration) -> dict:
    now = utc_now()
    with db() as conn:
        conn.execute(
            """
            INSERT INTO agents (
                agent_id, hostname, username, os, ip_address, label, campaign_id,
                user_agent, first_seen, last_seen, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            ON CONFLICT(agent_id) DO UPDATE SET
                hostname=excluded.hostname,
                username=excluded.username,
                os=excluded.os,
                ip_address=excluded.ip_address,
                label=excluded.label,
                campaign_id=excluded.campaign_id,
                user_agent=excluded.user_agent,
                last_seen=excluded.last_seen,
                status='active'
            """,
            (
                agent.agent_id,
                agent.hostname,
                agent.username,
                agent.os,
                agent.ip_address,
                agent.label,
                agent.campaign_id,
                agent.user_agent,
                now,
                now,
            ),
        )
    return {"agent_id": agent.agent_id, "registered_at": now}


@router.post("/agent/heartbeat")
def heartbeat(payload: Heartbeat) -> dict:
    now = utc_now()
    with db() as conn:
        row = conn.execute(
            "SELECT agent_id FROM agents WHERE agent_id = ?",
            (payload.agent_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Agent is not registered")

        conn.execute(
            """
            UPDATE agents
            SET last_seen = ?,
                status = ?,
                hostname = COALESCE(?, hostname),
                ip_address = COALESCE(?, ip_address)
            WHERE agent_id = ?
            """,
            (
                now,
                payload.status,
                payload.hostname,
                payload.ip_address,
                payload.agent_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO heartbeats(agent_id, seen_at, hostname, ip_address, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.agent_id,
                now,
                payload.hostname or "",
                payload.ip_address or "",
                payload.status,
            ),
        )
    return {"agent_id": payload.agent_id, "last_seen": now}


@router.get("/agent/{agent_id}/tasks")
def get_tasks(agent_id: str) -> dict:
    now = utc_now()
    with db() as conn:
        rows = conn.execute(
            """
            SELECT task_id, agent_id, task_type, command, args, created_at, status
            FROM tasks
            WHERE agent_id = ? AND status = 'pending'
            ORDER BY created_at ASC
            """,
            (agent_id,),
        ).fetchall()
        task_ids = [row["task_id"] for row in rows]
        if task_ids:
            conn.executemany(
                "UPDATE tasks SET status = 'dispatched', dispatched_at = ? WHERE task_id = ?",
                [(now, task_id) for task_id in task_ids],
            )

    tasks = rows_to_dicts(rows)
    for task in tasks:
        task["args"] = json.loads(task["args"] or "{}")
        task["status"] = "dispatched"
    return {"agent_id": agent_id, "tasks": tasks}


@router.post("/task/{task_id}/result")
def submit_task_result(task_id: str, result: TaskResult) -> dict:
    now = utc_now()
    with db() as conn:
        row = conn.execute(
            "SELECT task_id FROM tasks WHERE task_id = ? AND agent_id = ?",
            (task_id, result.agent_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Task not found for agent")

        conn.execute(
            """
            UPDATE tasks
            SET status = ?, output = ?, error = ?, executed_at = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (result.status, result.output, result.error, now, now, task_id),
        )
        conn.execute(
            "UPDATE agents SET last_seen = ?, status = 'active' WHERE agent_id = ?",
            (now, result.agent_id),
        )
    return {"task_id": task_id, "status": result.status, "executed_at": now}
