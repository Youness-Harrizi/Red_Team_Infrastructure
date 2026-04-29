# Project 2 — Authorized C2 Lab Framework

## 1. Project Overview

Build a lightweight **Command & Control lab framework** for authorized red team training, internal purple team exercises, and detection engineering.

The goal is to simulate controlled beaconing and tasking behavior in a safe lab environment so defenders can test visibility, alerting, and response workflows.

> **Scope note:** This project should be used only in environments where you have explicit authorization. The design intentionally avoids stealth bypass, persistence, credential theft, destructive actions, and unauthorized data exfiltration.

---

## 2. Main Objectives

- Understand how basic C2-style communication works.
- Generate controlled telemetry for SIEM, EDR, proxy, DNS, and network monitoring tools.
- Help blue teams validate detections for beaconing, suspicious parent-child processes, and unusual outbound traffic.
- Provide a safe internal platform for red team/purple team exercises.
- Build a modular framework that can be extended for benign simulations.

---

## 3. Core Features

### 3.1 Agent Registration

The lab agent connects to the server and registers basic metadata:

- Hostname
- Username
- Operating system
- Agent ID
- Internal IP address
- Start time

### 3.2 Heartbeat / Beacon Simulation

The agent periodically checks in with the server.

Configurable options:

- Beacon interval
- Random jitter
- Transport protocol
- Agent label
- Lab campaign ID

### 3.3 Task Queue

The server can assign safe tasks to the lab agent.

Allowed task examples:

- `whoami`
- `hostname`
- `ipconfig` / `ifconfig`
- `echo test`
- `sleep`
- `collect_system_info`

Avoid adding tasks that perform credential dumping, persistence, lateral movement, destructive actions, or unauthorized file collection.

### 3.4 Result Collection

The agent returns task output to the server.

The server stores:

- Agent ID
- Task ID
- Command name
- Execution timestamp
- Output
- Status

### 3.5 Operator Dashboard

A simple web dashboard can display:

- Active agents
- Last seen time
- Assigned tasks
- Task results
- Campaign summary
- Detection notes

---

## 4. Suggested Architecture

```text
+------------------+        HTTPS / WebSocket        +-------------------+
|                  |  ---------------------------->  |                   |
|   Lab Agent      |                                |   C2 Lab Server    |
|                  |  <----------------------------  |                   |
+------------------+        Tasking / Responses      +-------------------+
                                                        |
                                                        |
                                                        v
                                                +-------------------+
                                                |                   |
                                                |   Database        |
                                                |                   |
                                                +-------------------+
                                                        |
                                                        v
                                                +-------------------+
                                                |                   |
                                                |   Dashboard       |
                                                |                   |
                                                +-------------------+
```

---

## 5. Recommended Tech Stack

### Agent

- Language: Go or Python
- OS support: Windows and Linux
- Communication: HTTPS first, WebSocket later
- Config format: YAML or JSON

### Server

- Language: Python
- Framework: FastAPI or Flask
- API style: REST
- Authentication: API key or JWT for operator access

### Database

- SQLite for v1
- PostgreSQL for production-style lab usage

### Dashboard

- Simple HTML + Bootstrap for v1
- React later if you want a richer interface

---

## 6. Minimal Data Model

### Agent

```json
{
  "agent_id": "uuid",
  "hostname": "LAB-WIN-01",
  "username": "student",
  "os": "Windows 11",
  "ip_address": "192.168.56.10",
  "first_seen": "2026-04-29T10:00:00Z",
  "last_seen": "2026-04-29T10:05:00Z",
  "status": "active"
}
```

### Task

```json
{
  "task_id": "uuid",
  "agent_id": "uuid",
  "task_type": "hostname",
  "command": "hostname",
  "created_at": "2026-04-29T10:01:00Z",
  "executed_at": "2026-04-29T10:02:00Z",
  "status": "completed",
  "output": "LAB-WIN-01"
}
```

---

## 7. API Endpoints

### Agent API

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/agent/register` | Register a new agent |
| `POST` | `/api/agent/heartbeat` | Send check-in signal |
| `GET` | `/api/agent/{agent_id}/tasks` | Retrieve pending tasks |
| `POST` | `/api/task/{task_id}/result` | Submit task result |

### Operator API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/operators/agents` | List agents |
| `POST` | `/api/operators/tasks` | Create task |
| `GET` | `/api/operators/tasks` | List task results |
| `GET` | `/api/operators/campaigns` | View campaign summary |

---

## 8. V1 Development Roadmap

### Phase 1 — Basic Server

- Create FastAPI server.
- Add SQLite database.
- Implement agent registration.
- Implement heartbeat endpoint.
- Add basic operator API.

### Phase 2 — Basic Agent

- Create a simple agent.
- Add config file support.
- Register with server.
- Send periodic heartbeat.
- Pull tasks from server.

### Phase 3 — Safe Task Execution

- Implement an allowlist of safe commands.
- Execute only predefined task types.
- Return results to server.
- Log all task activity.

### Phase 4 — Dashboard

- Display registered agents.
- Show last seen time.
- Add task creation form.
- Display task results.

### Phase 5 — Detection Engineering Mode

- Add campaign labels.
- Export logs as JSON.
- Add Sigma rule mapping notes.
- Add MITRE ATT&CK mapping for simulated behavior.

---

## 9. Detection Engineering Use Cases

This project can help test detections for:

- Periodic outbound beaconing
- Suspicious command execution
- Unusual user-agent strings
- Rare external destinations
- Repeated small HTTP requests
- New process making network connections
- Non-browser processes communicating externally

Example mappings:

| Behavior | Possible Detection Focus |
|---|---|
| Agent heartbeat | Beaconing pattern |
| Task execution | Suspicious child process |
| Result submission | Unusual outbound POST |
| New agent registration | Unknown host activity |
| Repeated polling | Network periodicity |

---

## 10. Safety Controls

Recommended safeguards:

- Require server-side authentication.
- Restrict agent execution to lab networks.
- Use an allowlist of safe task types.
- Log every operator action.
- Display a clear lab banner in the dashboard.
- Disable arbitrary shell execution by default.
- Avoid persistence mechanisms.
- Avoid credential collection.
- Avoid unauthorized file collection.
- Avoid stealth bypass logic.

---

## 11. Future Improvements

Safe extensions you can add later:

- Docker-based lab deployment
- TLS certificate support
- SIEM log export
- Sysmon event correlation
- MITRE ATT&CK tagging
- Purple team exercise templates
- Agent uninstall command
- Campaign reporting module
- Detection coverage score

---

## 12. Example Folder Structure

```text
authorized-c2-lab/
├── agent/
│   ├── main.py
│   ├── config.yaml
│   ├── tasks.py
│   └── utils.py
├── server/
│   ├── app.py
│   ├── database.py
│   ├── models.py
│   ├── routes_agent.py
│   ├── routes_operator.py
│   └── auth.py
├── dashboard/
│   ├── index.html
│   ├── agents.html
│   └── tasks.html
├── detections/
│   ├── sigma_rules.md
│   └── siem_queries.md
├── docs/
│   ├── architecture.md
│   ├── setup.md
│   └── lab_scenarios.md
└── README.md
```

---

## 13. Deliverables

By the end of v1, the project should include:

- Working lab server
- Basic lab agent
- SQLite database
- Operator dashboard
- Safe task allowlist
- Activity logs
- Basic documentation
- Detection engineering notes

---

## 14. Success Criteria

The project is successful if it can:

- Register a lab agent.
- Show active agents in the dashboard.
- Send safe tasks to an agent.
- Receive and store task results.
- Generate useful logs for detection engineering.
- Support repeatable purple team exercises.
