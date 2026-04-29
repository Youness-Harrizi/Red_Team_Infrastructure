# Architecture

```text
Lab Agent  ->  FastAPI Server  ->  SQLite
    ^              |
    |              v
    +-------- Dashboard / Operator API
```

## Server

The server exposes two API groups:

- Agent API: registration, heartbeat, pending task retrieval, result submission
- Operator API: list agents, inspect agent detail, create/cancel/retry/rerun tasks, list task results, campaign summary, exports, operator logs

Agent endpoints require `X-Agent-Key`. Operator endpoints require `X-Operator-Key`.

## Agent

The Python agent:

1. Loads YAML config.
2. Registers metadata.
3. Sends a heartbeat.
4. Polls for pending tasks.
5. Executes only allowlisted safe task handlers.
6. Submits output back to the server.

## Data Storage

SQLite tables:

- `agents`
- `tasks`
- `heartbeats`
- `operator_logs`

The default database path is `./server/c2_lab.sqlite3`.

## Task Lifecycle

Tasks move through `pending`, `dispatched`, then `completed` or `failed`. Operators can cancel only `pending` tasks. Retrying a failed task or running a completed task again creates a new `pending` task linked with `parent_task_id`.

## Maintenance

The operator API includes bounded maintenance actions:

- prune heartbeat history while keeping the latest N rows per agent
- mark stale dispatched tasks as failed after a chosen age window
