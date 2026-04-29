import json

from fastapi.testclient import TestClient


def client_for(tmp_path, monkeypatch):
    monkeypatch.setenv("C2_LAB_DB", str(tmp_path / "lab.sqlite3"))
    monkeypatch.setenv("C2_LAB_DISABLE_AUTH", "true")
    from server.app import app

    return TestClient(app)


def register_agent(client: TestClient, agent_id: str = "agent-1") -> None:
    response = client.post(
        "/api/agent/register",
        json={
            "agent_id": agent_id,
            "hostname": "LAB-01",
            "username": "student",
            "os": "Linux",
            "ip_address": "127.0.0.1",
            "campaign_id": "training",
        },
    )
    assert response.status_code == 200


def test_dashboard_renders_without_auth(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Authorized C2 Lab" in response.text


def test_task_lifecycle_cancel_retry_and_rerun(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        register_agent(client)

        created = client.post(
            "/api/operators/tasks",
            json={"agent_id": "agent-1", "task_type": "echo", "args": {"text": "hello"}},
        )
        assert created.status_code == 200
        task_id = created.json()["task_id"]

        cancelled = client.post(f"/api/operators/tasks/{task_id}/cancel")
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"

        failed = client.post(
            "/api/operators/tasks",
            json={"agent_id": "agent-1", "task_type": "echo", "args": {"text": "retry"}},
        )
        failed_task_id = failed.json()["task_id"]
        fetched = client.get("/api/agent/agent-1/tasks")
        assert fetched.status_code == 200
        assert fetched.json()["tasks"][0]["task_id"] == failed_task_id
        result = client.post(
            f"/api/task/{failed_task_id}/result",
            json={"agent_id": "agent-1", "status": "failed", "error": "simulated"},
        )
        assert result.status_code == 200
        retry = client.post(f"/api/operators/tasks/{failed_task_id}/retry")
        assert retry.status_code == 200
        assert retry.json()["parent_task_id"] == failed_task_id

        completed = client.post(
            "/api/operators/tasks",
            json={"agent_id": "agent-1", "task_type": "echo", "args": {"text": "done"}},
        )
        completed_task_id = completed.json()["task_id"]
        client.get("/api/agent/agent-1/tasks")
        client.post(
            f"/api/task/{completed_task_id}/result",
            json={"agent_id": "agent-1", "status": "completed", "output": "done"},
        )
        rerun = client.post(f"/api/operators/tasks/{completed_task_id}/rerun")
        assert rerun.status_code == 200
        assert rerun.json()["parent_task_id"] == completed_task_id


def test_heartbeat_history_and_exports(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        register_agent(client)
        heartbeat = client.post(
            "/api/agent/heartbeat",
            json={
                "agent_id": "agent-1",
                "hostname": "LAB-01",
                "ip_address": "127.0.0.1",
                "status": "active",
            },
        )
        assert heartbeat.status_code == 200

        detail = client.get("/api/operators/agents/agent-1")
        assert detail.status_code == 200
        assert len(detail.json()["heartbeats"]) == 1

        tasks_export = client.get("/api/operators/export/tasks.jsonl")
        assert tasks_export.status_code == 200
        for line in tasks_export.text.splitlines():
            json.loads(line)

        agents_export = client.get("/api/operators/export/agents.json")
        assert agents_export.status_code == 200
        assert agents_export.json()["agents"][0]["agent_id"] == "agent-1"


def test_status_and_maintenance_endpoints(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        register_agent(client)
        for _ in range(3):
            assert client.post(
                "/api/agent/heartbeat",
                json={
                    "agent_id": "agent-1",
                    "hostname": "LAB-01",
                    "ip_address": "127.0.0.1",
                    "status": "active",
                },
            ).status_code == 200

        created = client.post(
            "/api/operators/tasks",
            json={"agent_id": "agent-1", "task_type": "sleep", "args": {"seconds": 99}},
        )
        assert created.status_code == 200
        fetched = client.get("/api/agent/agent-1/tasks")
        assert fetched.status_code == 200

        status = client.get("/api/operators/status")
        assert status.status_code == 200
        assert status.json()["heartbeat_count"] == 3
        assert status.json()["dispatched_task_count"] == 1

        prune = client.post("/api/operators/maintenance/prune-heartbeats?keep_latest=1")
        assert prune.status_code == 200
        assert prune.json()["deleted"] == 2

        fail = client.post("/api/operators/maintenance/fail-stale-dispatched?max_age_seconds=60")
        assert fail.status_code == 200
        assert fail.json()["failed"] == 0
        assert fail.json()["max_age_seconds"] == 60


def test_scenario_templates_queue_safe_tasks(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        register_agent(client, "agent-1")
        register_agent(client, "agent-2")

        scenarios = client.get("/api/operators/scenarios")
        assert scenarios.status_code == 200
        assert {item["scenario_id"] for item in scenarios.json()["scenarios"]} >= {
            "baseline_inventory",
            "network_visibility",
            "beacon_demo",
        }

        single = client.post(
            "/api/operators/scenarios/run",
            json={"scenario_id": "baseline_inventory", "agent_id": "agent-1"},
        )
        assert single.status_code == 200
        assert single.json()["agent_count"] == 1
        assert single.json()["task_count"] == 3

        campaign = client.post(
            "/api/operators/scenarios/run",
            json={"scenario_id": "beacon_demo", "campaign_id": "training"},
        )
        assert campaign.status_code == 200
        assert campaign.json()["agent_count"] == 2
        assert campaign.json()["task_count"] == 6

        tasks = client.get("/api/operators/tasks").json()["tasks"]
        safe_types = {"hostname", "whoami", "collect_system_info", "echo", "sleep"}
        assert all(task["task_type"] in safe_types for task in tasks)


def test_campaign_reports_include_scenarios_and_detection_focus(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        register_agent(client, "agent-1")
        run = client.post(
            "/api/operators/scenarios/run",
            json={"scenario_id": "baseline_inventory", "agent_id": "agent-1"},
        )
        assert run.status_code == 200

        report_json = client.get("/api/operators/reports/campaign.json?campaign_id=training")
        assert report_json.status_code == 200
        report = report_json.json()
        assert report["campaign_id"] == "training"
        assert report["agent_count"] == 1
        assert report["task_count"] == 3
        assert report["scenarios_used"]["baseline_inventory"] == 3
        assert any(item["task_type"] == "hostname" for item in report["detection_focus"])

        report_md = client.get("/api/operators/reports/campaign.md?campaign_id=training")
        assert report_md.status_code == 200
        assert "# Campaign Report: training" in report_md.text
        assert "Baseline Inventory" in report_md.text
