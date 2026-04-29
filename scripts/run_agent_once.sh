#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
python agent/main.py --config "${AGENT_CONFIG:-agent/config.yaml}" --once "$@"
