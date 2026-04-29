# Lab Scenarios

## Scenario 1: Basic Beaconing

1. Start the server.
2. Start one agent with a 10 second interval and 20 percent jitter.
3. Confirm repeated `/api/agent/heartbeat` requests in proxy, server, or EDR telemetry.

Detection focus:

- Periodic outbound HTTP requests
- Repeated small POST bodies
- Non-browser user-agent string

Dashboard shortcut:

- Run the `beacon_demo` scenario template against a selected agent.

## Scenario 2: Safe Task Execution

1. Queue `hostname`, `whoami`, or `collect_system_info` from the dashboard.
2. Let the agent poll and execute the task.
3. Review task output in the dashboard and local telemetry.

Detection focus:

- Script interpreter network activity
- Parent-child process relationships for `ipconfig`, `ifconfig`, or `ip addr`
- Outbound result submission

Dashboard shortcut:

- Run the `baseline_inventory` scenario template for host identity and metadata tasks.

## Scenario 3: Campaign Labels

1. Set `campaign_id` in `agent/config.yaml`.
2. Start multiple agents using distinct labels.
3. Review `/api/operators/campaigns`.

Detection focus:

- Grouped activity by lab campaign
- Host inventory and timing correlation

## Scenario 4: Operator Evidence Export

1. Run a short exercise with at least one completed task.
2. Export task history from `/api/operators/export/tasks.jsonl`.
3. Export agent inventory from `/api/operators/export/agents.json`.
4. Download a campaign report from `/api/operators/reports/campaign.md?campaign_id=<campaign>`.

Detection focus:

- Repeatable lab evidence
- Task/result timeline reconstruction
- Agent inventory comparison across exercises
- Debrief-ready Markdown campaign reporting

## Built-In Scenario Templates

- `baseline_inventory`: host identity and system metadata
- `network_visibility`: OS network configuration checks
- `beacon_demo`: benign timeline marker tasks around a short sleep
