# Authorized C2 Lab Framework

Lightweight Command & Control style lab framework for authorized red team training, purple team exercises, and detection engineering. It intentionally avoids stealth, persistence, credential collection, destructive behavior, arbitrary shell execution, and unauthorized file collection.

## What Is Included

- FastAPI server with SQLite persistence
- Agent registration and heartbeat endpoints
- Operator API protected by `X-Operator-Key`
- Agent API protected by `X-Agent-Key`
- Safe task queue with predefined task types only
- Built-in safe scenario templates for repeatable exercises
- Python lab agent with YAML config
- Dashboard for agents, campaigns, task queue controls, timeline views, and results
- Agent detail pages with heartbeat history
- JSON/JSONL exports for lab evidence
- Detection notes and lab scenario documentation

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
set -a && source .env && set +a
scripts/run_server.sh
```

Open the dashboard:

```text
http://127.0.0.1:8000/?api_key=change-me-operator-key
```

Run one agent beacon cycle in another terminal:

```bash
source .venv/bin/activate
python agent/main.py --config agent/config.yaml --once
```

For a continuous lab beacon, omit `--once`.

Point the agent at a server on another host/IP:

```bash
scripts/run_agent.sh --server-url http://<server-ip>:8000
```

One check-in against another host/IP:

```bash
scripts/run_agent_once.sh --server-url http://<server-ip>:8000
```

Optional runtime overrides:

```bash
scripts/run_agent.sh \
  --server-url http://<server-ip>:8000 \
  --campaign-id purple-team-01 \
  --label kali-lab-agent \
  --interval 15 \
  --jitter 25
```

## API Examples

List agents:

```bash
curl -H "X-Operator-Key: change-me-operator-key" \
  http://127.0.0.1:8000/api/operators/agents
```

Queue a safe task:

```bash
curl -X POST http://127.0.0.1:8000/api/operators/tasks \
  -H "X-Operator-Key: change-me-operator-key" \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"AGENT_ID_HERE","task_type":"hostname","args":{}}'
```

## Safe Task Types

- `whoami`
- `hostname`
- `ipconfig`
- `ifconfig`
- `echo`
- `sleep`
- `collect_system_info`

The server accepts only these task types. The agent independently enforces the same allowlist.

## Scenario Templates

Included scenarios are built only from safe allowlisted tasks:

- `baseline_inventory`: `hostname`, `whoami`, `collect_system_info`
- `network_visibility`: `ipconfig`, `ifconfig`
- `beacon_demo`: marker `echo`, short `sleep`, marker `echo`

## Reports

Campaign reports summarize agents, tasks, scenario usage, and detection focus:

```text
/api/operators/reports/campaign.md?campaign_id=<campaign>
/api/operators/reports/campaign.json?campaign_id=<campaign>
```

## Dashboard Workflow

- Use filters to narrow by campaign, agent status, task status, and task type.
- Open an agent detail page from the agent table to view metadata, task history, and heartbeat history.
- Queue tasks from the main console or an agent detail page.
- Run predefined safe scenario templates against one agent or a campaign.
- Cancel pending tasks before an agent receives them.
- Retry failed tasks or run completed tasks again. These create a new linked task row.
- Export agent inventory as JSON and task history as JSONL from the top navigation.
- Download campaign reports as Markdown or JSON from the campaign table.
- Use the runtime panel to confirm database path, auth mode, task row limit, and agent freshness windows.
- Use maintenance controls to prune heartbeat history and mark stale dispatched tasks failed.

## Runtime Configuration

```bash
C2_LAB_DB=./server/c2_lab.sqlite3
C2_LAB_DISABLE_AUTH=false
C2_LAB_ACTIVE_SECONDS=120
C2_LAB_STALE_SECONDS=900
C2_LAB_MAX_TASK_ROWS=100
```

`C2_LAB_ACTIVE_SECONDS` and `C2_LAB_STALE_SECONDS` control dashboard agent freshness. `C2_LAB_MAX_TASK_ROWS` controls how many task rows the dashboard shows.

## Project Layout

```text
agent/          Python lab agent and task handlers
server/         FastAPI app, routes, SQLite setup, auth
dashboard/      HTML/CSS dashboard templates
detections/     Detection engineering notes
docs/           Architecture, setup, scenarios
logs/           Local runtime log directory
```

## Safety Defaults

- Change the default keys in `.env` and `agent/config.yaml` before shared use.
- Bind the server to lab interfaces only.
- Keep task additions allowlisted and reviewed.
- Use this only where you have explicit authorization.

## No-Key Lab Mode

For an isolated lab where you do not want dashboard or API keys:

```bash
scripts/run_server_no_auth.sh
```

Dashboard:

```text
http://<your-machine-ip>:8000/
```

In this mode, agent and operator key checks are disabled. Use it only on an isolated authorized lab network.
