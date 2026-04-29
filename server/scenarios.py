from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ScenarioStep:
    task_type: str
    args: dict[str, Any]


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    name: str
    description: str
    steps: tuple[ScenarioStep, ...]


SCENARIOS: dict[str, Scenario] = {
    "baseline_inventory": Scenario(
        scenario_id="baseline_inventory",
        name="Baseline Inventory",
        description="Collect basic host identity and safe system metadata.",
        steps=(
            ScenarioStep("hostname", {}),
            ScenarioStep("whoami", {}),
            ScenarioStep("collect_system_info", {}),
        ),
    ),
    "network_visibility": Scenario(
        scenario_id="network_visibility",
        name="Network Visibility",
        description="Run OS-appropriate network configuration checks for telemetry.",
        steps=(
            ScenarioStep("ipconfig", {}),
            ScenarioStep("ifconfig", {}),
        ),
    ),
    "beacon_demo": Scenario(
        scenario_id="beacon_demo",
        name="Beacon Demo",
        description="Queue benign marker tasks around a short sleep to support timeline review.",
        steps=(
            ScenarioStep("echo", {"text": "scenario beacon_demo start"}),
            ScenarioStep("sleep", {"seconds": 5}),
            ScenarioStep("echo", {"text": "scenario beacon_demo complete"}),
        ),
    ),
}


def list_scenarios() -> list[dict[str, Any]]:
    return [
        {
            "scenario_id": scenario.scenario_id,
            "name": scenario.name,
            "description": scenario.description,
            "steps": [
                {"task_type": step.task_type, "args": step.args}
                for step in scenario.steps
            ],
        }
        for scenario in SCENARIOS.values()
    ]
