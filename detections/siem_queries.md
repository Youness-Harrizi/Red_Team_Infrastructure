# SIEM Query Notes

Adapt these examples to your SIEM schema.

## Heartbeat Requests

```text
http.request.method: POST
AND url.path: "/api/agent/heartbeat"
AND user_agent.original: "authorized-c2-lab-agent/1.0"
```

## Task Polling

```text
http.request.method: GET
AND url.path: "/api/agent/*/tasks"
```

## Result Submission

```text
http.request.method: POST
AND url.path: "/api/task/*/result"
```

## Agent Process Launching Network Utility

```text
process.parent.name: python*
AND process.name: (ipconfig OR ifconfig OR ip)
```
