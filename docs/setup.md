# Setup

## Requirements

- Python 3.10+
- A lab network or host where you have authorization to generate telemetry

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and `agent/config.yaml` so `OPERATOR_API_KEY` and `AGENT_SHARED_KEY` are not left at defaults.

## Start Server

```bash
set -a && source .env && set +a
scripts/run_server.sh
```

Use `--host 0.0.0.0` only on an isolated authorized lab network.

## Start Agent

```bash
python agent/main.py --config agent/config.yaml
```

Run a single check-in for testing:

```bash
python agent/main.py --config agent/config.yaml --once
```

## Run Agent Against Another Server

Use the server host or IP in `--server-url`:

```bash
scripts/run_agent.sh --server-url http://<server-ip>:8000
```

For a single registration/heartbeat/task cycle:

```bash
scripts/run_agent_once.sh --server-url http://<server-ip>:8000
```

You can also override lab metadata without editing `agent/config.yaml`:

```bash
scripts/run_agent.sh \
  --server-url http://<server-ip>:8000 \
  --campaign-id purple-team-01 \
  --label workstation-01
```

## Dashboard

```text
http://127.0.0.1:8000/?api_key=<operator-api-key>
```

The dashboard uses the same operator key as the API.

## No-Key Lab Mode

For an isolated authorized lab network:

```bash
scripts/run_server_no_auth.sh
```

Then open:

```text
http://<your-machine-ip>:8000/
```

You can override bind address and port:

```bash
HOST=0.0.0.0 PORT=8080 scripts/run_server_no_auth.sh
```

## Runtime Knobs

Set these in `.env`:

```bash
C2_LAB_ACTIVE_SECONDS=120
C2_LAB_STALE_SECONDS=900
C2_LAB_MAX_TASK_ROWS=100
```

The dashboard runtime panel shows the active values.
