#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/Pyranpu/brightspace-study-sync.git"
PLUGIN_DIR="${HOME}/.gemini/config/plugins/brightspace-study-sync"

if ! command -v git >/dev/null 2>&1; then
  echo "Error: git is required." >&2
  exit 1
fi

PY_CMD=""
if command -v python3 >/dev/null 2>&1; then
  PY_CMD="python3"
elif command -v python >/dev/null 2>&1; then
  PY_CMD="python"
else
  echo "Error: Python 3 is required on PATH." >&2
  exit 1
fi

mkdir -p "$(dirname "${PLUGIN_DIR}")"
if [ -d "${PLUGIN_DIR}/.git" ]; then
  echo "Updating existing brightspace-study-sync plugin..."
  git -C "${PLUGIN_DIR}" pull --ff-only
elif [ -e "${PLUGIN_DIR}" ]; then
  echo "Error: ${PLUGIN_DIR} already exists without .git. Remove or move it first." >&2
  exit 1
else
  echo "Cloning brightspace-study-sync into ${PLUGIN_DIR}..."
  git clone "${REPO_URL}" "${PLUGIN_DIR}"
fi

if [ "${PY_CMD}" != "python" ] && [ -f "${PLUGIN_DIR}/mcp_config.json" ]; then
  "${PY_CMD}" - "${PLUGIN_DIR}/mcp_config.json" "${PY_CMD}" <<'EOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
data = json.loads(p.read_text(encoding="utf-8"))
data["mcpServers"]["study_panel"]["command"] = sys.argv[2]
p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
EOF
fi

echo ""
echo "Installed Brightspace Study Sync v0.2.0 to ${PLUGIN_DIR}"
echo "Optional terminal setup: ${PY_CMD} \"${PLUGIN_DIR}/scripts/course_sync.py\" setup"
echo "Or open Antigravity, enable 'Brightspace Study Sync' in Plugins Manager, and paste any Brightspace course URL with /brightspace-sync."
