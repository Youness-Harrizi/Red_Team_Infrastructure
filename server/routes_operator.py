import json
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response

from server.auth import get_settings, require_operator_key
from server.database import db, log_operator_action, rows_to_dicts, utc_now
from server.models import CreateTask, RunScenario, TASK_COMMANDS
from server.scenarios import SCENARIOS, list_scenarios

router = APIRouter(
    prefix="/api/operators",
    tags=["operator"],
    dependencies=[Depends(require_operator_key)],
)

TASK_DETECTION_FOCUS = {
    "whoami": "user context validation and script-launched identity checks",
    "hostname": "host identity collection",
    "ipconfig": "Windows network configuration command execution",
    "ifconfig": "Linux network configuration command execution",
    "echo": "benign operator marker task",
    "sleep": "task timing and beacon timeline correlation",
    "collect_system_info": "basic system inventory collection",
}


def effective_agent_status(last_seen: str, stored_status: str) -> str:
    try:
        seen = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
    except ValueError:
        return stored_status

    age = (datetime.now(UTC) - seen).total_seconds()
    settings = get_settings()
    if age <= settings.active_seconds:
        return "active"
    if age <= settings.stale_seconds:
        return "stale"
    return "offline"


def add_effective_status(agents: list[dict]) -> list[dict]:
    for agent in agents:
        agent["effective_status"] = effective_agent_status(
            agent["last_seen"],
            agent.get("status", "unknown"),
        )
    return agents


def decode_task_args(tasks: list[dict]) -> list[dict]:
    for task in tasks:
        task["args"] = json.loads(task["args"] or "{}")
    return tasks


def count_by(items: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(key) or "unknown")
        counts[value] = counts.get(value, 0) + 1
    return counts


def scenario_counts(tasks: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for task in tasks:
        notes = str(task.get("notes") or "")
        if notes.startswith("scenario:"):
            scenario_id = notes.split(":", 1)[1]
            counts[scenario_id] = counts.get(scenario_id, 0) + 1
    return counts


def normalize_task_args(task_type: str, args: dict) -> dict:
    if task_type == "echo":
        text = str(args.get("text", "test"))[:200]
        return {"text": text}
    if task_type == "sleep":
        try:
            seconds = int(args.get("seconds", 5))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="sleep.seconds must be an integer") from exc
        return {"seconds": max(1, min(seconds, 30))}
    return {}


def insert_task(
    payload: CreateTask,
    parent_task_id: str | None = None,
    notes: str = "",
) -> dict:
    task_id = str(uuid4())
    now = utc_now()
    command = TASK_COMMANDS[payload.task_type]
    args_json = json.dumps(normalize_task_args(payload.task_type, payload.args))

    with db() as conn:
        agent = conn.execute(
            "SELECT agent_id FROM agents WHERE agent_id = ?",
            (payload.agent_id,),
        ).fetchone()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        conn.execute(
            """
            INSERT INTO tasks(
                task_id, agent_id, task_type, command, args, created_at,
                updated_at, parent_task_id, notes, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                task_id,
                payload.agent_id,
                payload.task_type,
                command,
                args_json,
                now,
                now,
                parent_task_id,
                notes,
            ),
        )

    return {
        "task_id": task_id,
        "agent_id": payload.agent_id,
        "task_type": payload.task_type,
        "status": "pending",
        "created_at": now,
        "parent_task_id": parent_task_id,
    }


@router.get("/agents")
def list_agents(campaign_id: str | None = None, status: str | None = None) -> dict:
    clauses = []
    params: list[str] = []
    if campaign_id:
        clauses.append("campaign_id = ?")
        params.append(campaign_id)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db() as conn:
        rows = conn.execute(
            f"""
            SELECT agent_id, hostname, username, os, ip_address, label, campaign_id,
                   first_seen, last_seen, status
            FROM agents
            {where}
            ORDER BY last_seen DESC
            """,
            params,
        ).fetchall()

    agents = add_effective_status(rows_to_dicts(rows))
    if status:
        agents = [agent for agent in agents if agent["effective_status"] == status]
    return {"agents": agents}


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str) -> dict:
    with db() as conn:
        agent = conn.execute(
            """
            SELECT agent_id, hostname, username, os, ip_address, label, campaign_id,
                   first_seen, last_seen, status
            FROM agents
            WHERE agent_id = ?
            """,
            (agent_id,),
        ).fetchone()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        tasks = conn.execute(
            """
            SELECT task_id, agent_id, task_type, command, args, created_at,
                   dispatched_at, executed_at, cancelled_at, updated_at,
                   parent_task_id, notes, status, output, error
            FROM tasks
            WHERE agent_id = ?
            ORDER BY created_at DESC
            LIMIT 100
            """,
            (agent_id,),
        ).fetchall()
        heartbeats = conn.execute(
            """
            SELECT seen_at, hostname, ip_address, status
            FROM heartbeats
            WHERE agent_id = ?
            ORDER BY seen_at DESC
            LIMIT 25
            """,
            (agent_id,),
        ).fetchall()

    agent_data = add_effective_status([dict(agent)])[0]
    return {
        "agent": agent_data,
        "tasks": decode_task_args(rows_to_dicts(tasks)),
        "heartbeats": rows_to_dicts(heartbeats),
    }


@router.post("/tasks")
def create_task(payload: CreateTask) -> dict:
    task = insert_task(payload)
    log_operator_action("create_task", f"{payload.task_type} for {payload.agent_id}")
    return task


@router.get("/scenarios")
def scenarios() -> dict:
    return {"scenarios": list_scenarios()}


@router.post("/scenarios/run")
def run_scenario(payload: RunScenario) -> dict:
    scenario = SCENARIOS.get(payload.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    if not payload.agent_id and not payload.campaign_id:
        raise HTTPException(status_code=422, detail="agent_id or campaign_id is required")

    target_agents: list[dict]
    if payload.agent_id:
        target_agents = [get_agent(payload.agent_id)["agent"]]
    else:
        target_agents = list_agents(campaign_id=payload.campaign_id)["agents"]

    if payload.only_active:
        target_agents = [
            agent for agent in target_agents
            if agent.get("effective_status") == "active"
        ]

    created_tasks = []
    for agent in target_agents:
        for step in scenario.steps:
            created_tasks.append(
                insert_task(
                    CreateTask(
                        agent_id=agent["agent_id"],
                        task_type=step.task_type,
                        args=step.args,
                    ),
                    notes=f"scenario:{scenario.scenario_id}",
                )
            )

    log_operator_action(
        "run_scenario",
        f"{scenario.scenario_id} agents={len(target_agents)} tasks={len(created_tasks)}",
    )
    return {
        "scenario_id": scenario.scenario_id,
        "agent_count": len(target_agents),
        "task_count": len(created_tasks),
        "tasks": created_tasks,
    }


@router.get("/tasks")
def list_tasks(
    agent_id: str | None = None,
    status: str | None = None,
    task_type: str | None = None,
    campaign_id: str | None = None,
) -> dict:
    clauses = []
    params: list[str] = []
    if agent_id:
        clauses.append("t.agent_id = ?")
        params.append(agent_id)
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if task_type:
        clauses.append("t.task_type = ?")
        params.append(task_type)
    if campaign_id:
        clauses.append("a.campaign_id = ?")
        params.append(campaign_id)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db() as conn:
        rows = conn.execute(
            f"""
            SELECT t.task_id, t.agent_id, a.hostname, a.campaign_id, t.task_type,
                   t.command, t.args, t.created_at, t.dispatched_at, t.executed_at,
                   t.cancelled_at, t.updated_at, t.parent_task_id, t.notes,
                   t.status, t.output, t.error
            FROM tasks t
            LEFT JOIN agents a ON a.agent_id = t.agent_id
            {where}
            ORDER BY t.created_at DESC
            """,
            params,
        ).fetchall()

    return {"tasks": decode_task_args(rows_to_dicts(rows))}


@router.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str) -> dict:
    now = utc_now()
    with db() as conn:
        task = conn.execute(
            "SELECT task_id, status FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        if task["status"] != "pending":
            raise HTTPException(status_code=409, detail="Only pending tasks can be cancelled")

        conn.execute(
            """
            UPDATE tasks
            SET status = 'cancelled', cancelled_at = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (now, now, task_id),
        )

    log_operator_action("cancel_task", task_id)
    return {"task_id": task_id, "status": "cancelled", "cancelled_at": now}


def clone_task(task_id: str, required_status: str, action: str) -> dict:
    with db() as conn:
        source = conn.execute(
            """
            SELECT agent_id, task_type, args, status
            FROM tasks
            WHERE task_id = ?
            """,
            (task_id,),
        ).fetchone()

    if not source:
        raise HTTPException(status_code=404, detail="Task not found")
    if source["status"] != required_status:
        raise HTTPException(
            status_code=409,
            detail=f"Task must be {required_status} before {action}",
        )

    payload = CreateTask(
        agent_id=source["agent_id"],
        task_type=source["task_type"],
        args=json.loads(source["args"] or "{}"),
    )
    task = insert_task(payload, parent_task_id=task_id, notes=f"{action} of {task_id}")
    log_operator_action(action, f"{task_id} -> {task['task_id']}")
    return task


@router.post("/tasks/{task_id}/retry")
def retry_task(task_id: str) -> dict:
    return clone_task(task_id, required_status="failed", action="retry_task")


@router.post("/tasks/{task_id}/rerun")
def rerun_task(task_id: str) -> dict:
    return clone_task(task_id, required_status="completed", action="rerun_task")


@router.get("/campaigns")
def campaign_summary() -> dict:
    with db() as conn:
        rows = conn.execute(
            """
            SELECT
                a.campaign_id,
                COUNT(DISTINCT a.agent_id) AS agent_count,
                COUNT(t.task_id) AS task_count,
                SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) AS completed_tasks,
                SUM(CASE WHEN t.status = 'failed' THEN 1 ELSE 0 END) AS failed_tasks,
                SUM(CASE WHEN t.status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_tasks,
                MAX(a.last_seen) AS last_seen
            FROM agents a
            LEFT JOIN tasks t ON t.agent_id = a.agent_id
            GROUP BY a.campaign_id
            ORDER BY last_seen DESC
            """
        ).fetchall()
    return {"campaigns": rows_to_dicts(rows)}


def build_campaign_report(campaign_id: str) -> dict:
    agents = list_agents(campaign_id=campaign_id)["agents"]
    tasks = list_tasks(campaign_id=campaign_id)["tasks"]
    task_type_counts = count_by(tasks, "task_type")
    status_counts = count_by(tasks, "status")
    scenarios_used = scenario_counts(tasks)
    detection_focus = [
        {
            "task_type": task_type,
            "count": count,
            "focus": TASK_DETECTION_FOCUS.get(task_type, "general lab task telemetry"),
        }
        for task_type, count in sorted(task_type_counts.items())
    ]
    return {
        "campaign_id": campaign_id,
        "generated_at": utc_now(),
        "agent_count": len(agents),
        "task_count": len(tasks),
        "agents": agents,
        "status_counts": status_counts,
        "task_type_counts": task_type_counts,
        "scenarios_used": scenarios_used,
        "detection_focus": detection_focus,
        "tasks": tasks,
    }


def render_campaign_report_markdown(report: dict) -> str:
    lines = [
        f"# Campaign Report: {report['campaign_id']}",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Summary",
        "",
        f"- Agents: {report['agent_count']}",
        f"- Tasks: {report['task_count']}",
        "",
        "## Task Status",
        "",
    ]
    if report["status_counts"]:
        lines.extend(
            f"- {status}: {count}"
            for status, count in sorted(report["status_counts"].items())
        )
    else:
        lines.append("- No tasks recorded")

    lines.extend(["", "## Task Types", ""])
    if report["task_type_counts"]:
        lines.extend(
            f"- {task_type}: {count}"
            for task_type, count in sorted(report["task_type_counts"].items())
        )
    else:
        lines.append("- No task types recorded")

    lines.extend(["", "## Scenarios Used", ""])
    if report["scenarios_used"]:
        for scenario_id, count in sorted(report["scenarios_used"].items()):
            scenario = SCENARIOS.get(scenario_id)
            name = scenario.name if scenario else scenario_id
            lines.append(f"- {name} (`{scenario_id}`): {count} queued tasks")
    else:
        lines.append("- No scenario-tagged tasks recorded")

    lines.extend(["", "## Agents", ""])
    if report["agents"]:
        for agent in report["agents"]:
            lines.append(
                f"- {agent['hostname']} (`{agent['agent_id']}`), "
                f"{agent['effective_status']}, last seen {agent['last_seen']}"
            )
    else:
        lines.append("- No agents in campaign")

    lines.extend(["", "## Detection Focus", ""])
    if report["detection_focus"]:
        for item in report["detection_focus"]:
            lines.append(
                f"- `{item['task_type']}` ({item['count']}): {item['focus']}"
            )
    else:
        lines.append("- No detection focus available")

    lines.extend(["", "## Recent Tasks", ""])
    for task in report["tasks"][:25]:
        lines.append(
            f"- `{task['task_id']}` {task['task_type']} on "
            f"{task.get('hostname') or task['agent_id']}: {task['status']}"
        )
    if not report["tasks"]:
        lines.append("- No tasks recorded")
    return "\n".join(lines) + "\n"


@router.get("/reports/campaign.json")
def campaign_report_json(campaign_id: str) -> Response:
    report = build_campaign_report(campaign_id)
    return Response(
        content=json.dumps(report, indent=2, sort_keys=True) + "\n",
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{campaign_id}-report.json"'},
    )


@router.get("/reports/campaign.md")
def campaign_report_markdown(campaign_id: str) -> Response:
    report = build_campaign_report(campaign_id)
    return Response(
        content=render_campaign_report_markdown(report),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{campaign_id}-report.md"'},
    )


@router.get("/logs")
def operator_logs() -> dict:
    with db() as conn:
        rows = conn.execute(
            """
            SELECT action, details, created_at
            FROM operator_logs
            ORDER BY created_at DESC
            LIMIT 100
            """
        ).fetchall()
    return {"logs": rows_to_dicts(rows)}


@router.get("/status")
def operator_status() -> dict:
    settings = get_settings()
    with db() as conn:
        agent_count = conn.execute("SELECT COUNT(*) AS count FROM agents").fetchone()["count"]
        task_count = conn.execute("SELECT COUNT(*) AS count FROM tasks").fetchone()["count"]
        heartbeat_count = conn.execute("SELECT COUNT(*) AS count FROM heartbeats").fetchone()["count"]
        pending_count = conn.execute(
            "SELECT COUNT(*) AS count FROM tasks WHERE status = 'pending'"
        ).fetchone()["count"]
        dispatched_count = conn.execute(
            "SELECT COUNT(*) AS count FROM tasks WHERE status = 'dispatched'"
        ).fetchone()["count"]
    agents = list_agents()["agents"]
    status_counts = {"active": 0, "stale": 0, "offline": 0}
    for agent in agents:
        status_counts[agent["effective_status"]] = status_counts.get(agent["effective_status"], 0) + 1
    return {
        "database_path": settings.database_path,
        "disable_auth": settings.disable_auth,
        "active_seconds": settings.active_seconds,
        "stale_seconds": settings.stale_seconds,
        "max_task_rows": settings.max_task_rows,
        "agent_count": agent_count,
        "task_count": task_count,
        "heartbeat_count": heartbeat_count,
        "pending_task_count": pending_count,
        "dispatched_task_count": dispatched_count,
        "agent_status_counts": status_counts,
    }


@router.post("/maintenance/prune-heartbeats")
def prune_heartbeats(keep_latest: int = 100) -> dict:
    keep_latest = max(1, min(keep_latest, 1000))
    with db() as conn:
        before = conn.execute("SELECT COUNT(*) AS count FROM heartbeats").fetchone()["count"]
        conn.execute(
            """
            DELETE FROM heartbeats
            WHERE heartbeat_id NOT IN (
                SELECT heartbeat_id FROM (
                    SELECT heartbeat_id,
                           ROW_NUMBER() OVER (
                               PARTITION BY agent_id
                               ORDER BY seen_at DESC, heartbeat_id DESC
                           ) AS row_num
                    FROM heartbeats
                )
                WHERE row_num <= ?
            )
            """,
            (keep_latest,),
        )
        after = conn.execute("SELECT COUNT(*) AS count FROM heartbeats").fetchone()["count"]
    deleted = before - after
    log_operator_action("prune_heartbeats", f"keep_latest={keep_latest} deleted={deleted}")
    return {"deleted": deleted, "remaining": after, "keep_latest": keep_latest}


@router.post("/maintenance/fail-stale-dispatched")
def fail_stale_dispatched(max_age_seconds: int = 900) -> dict:
    max_age_seconds = max(60, min(max_age_seconds, 86400))
    now = utc_now()
    cutoff_epoch = datetime.now(UTC).timestamp() - max_age_seconds
    with db() as conn:
        rows = conn.execute(
            """
            SELECT task_id, dispatched_at
            FROM tasks
            WHERE status = 'dispatched' AND dispatched_at IS NOT NULL
            """
        ).fetchall()
        stale_task_ids = []
        for row in rows:
            dispatched = datetime.fromisoformat(row["dispatched_at"].replace("Z", "+00:00"))
            if dispatched.timestamp() <= cutoff_epoch:
                stale_task_ids.append(row["task_id"])
        if stale_task_ids:
            conn.executemany(
                """
                UPDATE tasks
                SET status = 'failed',
                    error = 'Task marked failed by stale-dispatched maintenance',
                    updated_at = ?
                WHERE task_id = ?
                """,
                [(now, task_id) for task_id in stale_task_ids],
            )
    log_operator_action(
        "fail_stale_dispatched",
        f"max_age_seconds={max_age_seconds} failed={len(stale_task_ids)}",
    )
    return {"failed": len(stale_task_ids), "max_age_seconds": max_age_seconds}


@router.get("/export/tasks.jsonl")
def export_tasks_jsonl() -> Response:
    tasks = list_tasks()["tasks"]
    body = "\n".join(json.dumps(task, sort_keys=True) for task in tasks)
    if body:
        body += "\n"
    return Response(
        content=body,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": 'attachment; filename="tasks.jsonl"'},
    )


@router.get("/export/agents.json")
def export_agents_json() -> Response:
    agents = list_agents()["agents"]
    return Response(
        content=json.dumps({"agents": agents}, indent=2, sort_keys=True) + "\n",
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="agents.json"'},
    )
