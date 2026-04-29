# Sigma Mapping Notes

These are starter notes for detection engineering. Tune paths, process names, and network fields to your environment.

## Periodic Lab Beacon

Detection idea:

- Same source host repeatedly sends small HTTP POST requests to the lab server.
- User agent equals `authorized-c2-lab-agent/1.0`.
- URI path includes `/api/agent/heartbeat`.

Possible fields:

- `url.path`
- `http.request.method`
- `user_agent.original`
- `source.ip`
- `destination.ip`
- `destination.port`

## Lab Task Result Submission

Detection idea:

- HTTP POST to `/api/task/*/result`.
- Response follows recent task polling from `/api/agent/*/tasks`.

Possible fields:

- `url.path`
- `http.request.method`
- `http.request.body.bytes`
- `process.name`
- `process.parent.name`

## Safe Network Utility Execution

Detection idea:

- Python agent process starts `ipconfig`, `ifconfig`, or `ip addr`.
- This is benign in the lab but useful for validating command execution detections.

Possible fields:

- `process.name`
- `process.command_line`
- `process.parent.name`
- `host.name`
