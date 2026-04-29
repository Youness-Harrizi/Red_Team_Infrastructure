from pathlib import Path

from agent.utils import load_config


def test_load_config_allows_runtime_server_override(tmp_path):
    config_file = tmp_path / "agent.yaml"
    agent_id_file = tmp_path / "agent_id.txt"
    config_file.write_text(
        "\n".join(
            [
                'server_url: "http://127.0.0.1:8000"',
                'agent_shared_key: "from-file"',
                f'agent_id_path: "{agent_id_file}"',
                'campaign_id: "file-campaign"',
            ]
        ),
        encoding="utf-8",
    )

    config = load_config(
        str(config_file),
        overrides={
            "server_url": "http://192.168.3.3:8000/",
            "agent_shared_key": "from-cli",
            "campaign_id": "remote-lab",
        },
    )

    assert config["server_url"] == "http://192.168.3.3:8000"
    assert config["agent_shared_key"] == "from-cli"
    assert config["campaign_id"] == "remote-lab"
    assert config["agent_id"]
    assert Path(agent_id_file).exists()
