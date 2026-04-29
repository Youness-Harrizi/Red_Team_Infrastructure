from pathlib import Path
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from server.auth import get_settings, require_operator_key
from server.database import init_db, log_operator_action, utc_now
from server.models import TASK_COMMANDS
from server.routes_agent import router as agent_router
from server.routes_operator import (
    campaign_summary,
    cancel_task,
    create_task,
    get_agent,
    list_agents,
    list_tasks,
    operator_status,
    prune_heartbeats,
    fail_stale_dispatched,
    retry_task,
    rerun_task,
    run_scenario,
    router as operator_router,
)
from server.models import CreateTask, RunScenario
from server.scenarios import list_scenarios

BASE_DIR = Path(__file__).resolve().parent.parent

app = FastAPI(
    title="Authorized C2 Lab Framework",
    description="Safe C2-style telemetry simulator for authorized labs.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "dashboard"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "dashboard")

app.include_router(agent_router)
app.include_router(operator_router)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "time": utc_now()}


@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    campaign_id: str | None = None,
    agent_status: str | None = None,
    task_status: str | None = None,
    task_type: str | None = None,
    _: None = Depends(require_operator_key),
) -> HTMLResponse:
    api_key = request.query_params.get("api_key", "")
    settings = get_settings()
    agents = list_agents(campaign_id=campaign_id, status=agent_status)["agents"]
    tasks = list_tasks(
        status=task_status,
        task_type=task_type,
        campaign_id=campaign_id,
    )["tasks"][: settings.max_task_rows]
    campaigns = campaign_summary()["campaigns"]
    status = operator_status()
    filters = {
        "campaign_id": campaign_id or "",
        "agent_status": agent_status or "",
        "task_status": task_status or "",
        "task_type": task_type or "",
    }

    return templates.TemplateResponse(
        name="index.html",
        request=request,
        context={
            "request": request,
            "agents": agents,
            "tasks": tasks,
            "campaigns": campaigns,
            "task_types": list(TASK_COMMANDS.keys()),
            "scenarios": list_scenarios(),
            "api_key": api_key,
            "api_query": build_api_query(api_key),
            "filters": filters,
            "status": status,
            "disable_auth": settings.disable_auth,
        },
    )


@app.post("/dashboard/tasks")
def create_dashboard_task(
    agent_id: str = Form(...),
    task_type: str = Form(...),
    echo_text: str = Form(default="test"),
    sleep_seconds: int = Form(default=5),
    api_key: str = Form(default=""),
    next_url: str = Form(default="/"),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    if task_type not in TASK_COMMANDS:
        raise HTTPException(status_code=422, detail="Task type is not allowlisted")

    args = {}
    if task_type == "echo":
        args = {"text": echo_text}
    elif task_type == "sleep":
        args = {"seconds": sleep_seconds}

    create_task(CreateTask(agent_id=agent_id, task_type=task_type, args=args))
    log_operator_action("dashboard_create_task", f"{task_type} for {agent_id}")
    redirect_url = redirect_target(next_url, api_key)
    return RedirectResponse(url=redirect_url, status_code=303)


@app.post("/dashboard/scenarios/run")
def run_dashboard_scenario(
    scenario_id: str = Form(...),
    target_mode: str = Form(default="agent"),
    agent_id: str = Form(default=""),
    campaign_id: str = Form(default=""),
    only_active: bool = Form(default=False),
    api_key: str = Form(default=""),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    payload = RunScenario(
        scenario_id=scenario_id,
        agent_id=agent_id if target_mode == "agent" else None,
        campaign_id=campaign_id if target_mode == "campaign" else None,
        only_active=only_active,
    )
    run_scenario(payload)
    return RedirectResponse(url=with_api_key("/", api_key), status_code=303)


@app.get("/agents/{agent_id}", response_class=HTMLResponse)
def agent_detail(
    agent_id: str,
    request: Request,
    _: None = Depends(require_operator_key),
) -> HTMLResponse:
    api_key = request.query_params.get("api_key", "")
    data = get_agent(agent_id)
    return templates.TemplateResponse(
        name="agent_detail.html",
        request=request,
        context={
            "request": request,
            "agent": data["agent"],
            "tasks": data["tasks"],
            "heartbeats": data["heartbeats"],
            "task_types": list(TASK_COMMANDS.keys()),
            "scenarios": list_scenarios(),
            "api_key": api_key,
            "api_query": build_api_query(api_key),
            "disable_auth": get_settings().disable_auth,
        },
    )


@app.post("/dashboard/tasks/{task_id}/cancel")
def cancel_dashboard_task(
    task_id: str,
    api_key: str = Form(default=""),
    next_url: str = Form(default="/"),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    cancel_task(task_id)
    return RedirectResponse(url=redirect_target(next_url, api_key), status_code=303)


@app.post("/dashboard/tasks/{task_id}/retry")
def retry_dashboard_task(
    task_id: str,
    api_key: str = Form(default=""),
    next_url: str = Form(default="/"),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    retry_task(task_id)
    return RedirectResponse(url=redirect_target(next_url, api_key), status_code=303)


@app.post("/dashboard/tasks/{task_id}/rerun")
def rerun_dashboard_task(
    task_id: str,
    api_key: str = Form(default=""),
    next_url: str = Form(default="/"),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    rerun_task(task_id)
    return RedirectResponse(url=redirect_target(next_url, api_key), status_code=303)


@app.post("/dashboard/maintenance/prune-heartbeats")
def prune_heartbeats_dashboard(
    keep_latest: int = Form(default=100),
    api_key: str = Form(default=""),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    prune_heartbeats(keep_latest=keep_latest)
    return RedirectResponse(url=with_api_key("/", api_key), status_code=303)


@app.post("/dashboard/maintenance/fail-stale-dispatched")
def fail_stale_dispatched_dashboard(
    max_age_seconds: int = Form(default=900),
    api_key: str = Form(default=""),
    _: None = Depends(require_operator_key),
) -> RedirectResponse:
    fail_stale_dispatched(max_age_seconds=max_age_seconds)
    return RedirectResponse(url=with_api_key("/", api_key), status_code=303)


def build_api_query(api_key: str) -> str:
    if get_settings().disable_auth or not api_key:
        return ""
    return "?" + urlencode({"api_key": api_key})


def with_api_key(path: str, api_key: str) -> str:
    if get_settings().disable_auth or not api_key:
        return path
    separator = "&" if "?" in path else "?"
    return f"{path}{separator}{urlencode({'api_key': api_key})}"


def redirect_target(next_url: str, api_key: str) -> str:
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = "/"
    return with_api_key(next_url, api_key)
