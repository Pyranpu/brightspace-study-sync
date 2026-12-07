#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/Pyranpu/brightspace-study-sync.git"
TAR_URL="https://github.com/Pyranpu/brightspace-study-sync/archive/refs/heads/main.tar.gz"
PLUGIN_DIR="${BRIGHTSPACE_PLUGIN_DIR:-${HOME}/.gemini/config/plugins/brightspace-study-sync}"

PY_CMD=""
for cand in python3 python; do
  if command -v "${cand}" >/dev/null 2>&1; then
    if "${cand}" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1; then
      PY_CMD="${cand}"
      break
    fi
  fi
done
if [ -z "${PY_CMD}" ]; then
  echo "Error: Python 3.10+ is required on PATH." >&2
  exit 1
fi

HAS_GIT=0
if command -v git >/dev/null 2>&1; then
  HAS_GIT=1
fi

mkdir -p "$(dirname "${PLUGIN_DIR}")"

UPDATED_VIA_GIT=0
if [ -L "${PLUGIN_DIR}" ]; then
  echo "Removing symlink at ${PLUGIN_DIR}..."
  rm -f "${PLUGIN_DIR}"
elif [ -d "${PLUGIN_DIR}/.git" ] && [ "${HAS_GIT}" -eq 1 ]; then
  echo "Updating existing brightspace-study-sync plugin..."
  git -C "${PLUGIN_DIR}" checkout -- mcp_config.json >/dev/null 2>&1 || true
  if git -C "${PLUGIN_DIR}" pull --ff-only; then
    UPDATED_VIA_GIT=1
  else
    echo "git pull did not fast-forward cleanly; reinstalling fresh copy..."
    rm -rf "${PLUGIN_DIR}"
  fi
elif [ -e "${PLUGIN_DIR}" ]; then
  if [ -f "${PLUGIN_DIR}/plugin.json" ]; then
    echo "Replacing existing non-git plugin copy at ${PLUGIN_DIR}..."
    rm -rf "${PLUGIN_DIR}"
  else
    BACKUP_DIR="${PLUGIN_DIR}.bak-$(date +%Y%m%d%H%M%S)"
    echo "Moving existing non-plugin folder aside to ${BACKUP_DIR}..."
    mv "${PLUGIN_DIR}" "${BACKUP_DIR}"
  fi
fi

if [ "${UPDATED_VIA_GIT}" -eq 0 ] && [ ! -e "${PLUGIN_DIR}" ]; then
  CLONED=0
  if [ "${HAS_GIT}" -eq 1 ]; then
    echo "Cloning brightspace-study-sync into ${PLUGIN_DIR}..."
    if git clone "${REPO_URL}" "${PLUGIN_DIR}"; then
      CLONED=1
    else
      echo "git clone failed; falling back to GitHub tarball..."
      rm -rf "${PLUGIN_DIR}"
    fi
  fi
  if [ "${CLONED}" -eq 0 ]; then
    if ! command -v curl >/dev/null 2>&1 || ! command -v tar >/dev/null 2>&1; then
      echo "Error: git is missing and curl/tar fallback is unavailable." >&2
      exit 1
    fi
    echo "Downloading brightspace-study-sync archive into ${PLUGIN_DIR}..."
    TMP_ROOT="$(mktemp -d)"
    trap 'rm -rf "${TMP_ROOT}"' EXIT
    curl -fsSL "${TAR_URL}" -o "${TMP_ROOT}/main.tar.gz"
    tar -xzf "${TMP_ROOT}/main.tar.gz" -C "${TMP_ROOT}"
    mv "${TMP_ROOT}/brightspace-study-sync-main" "${PLUGIN_DIR}"
  fi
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

INSTALLED_VERSION="unknown"
if [ -f "${PLUGIN_DIR}/plugin.json" ]; then
  INSTALLED_VERSION="$("${PY_CMD}" - "${PLUGIN_DIR}/plugin.json" <<'EOF'
import json, sys
from pathlib import Path
print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("version", "unknown"))
EOF
)"
fi

STARTER_DIR="${HOME}/Documents/Brightspace-Courses"
mkdir -p "${STARTER_DIR}"

echo ""
echo "Installed Brightspace Study Sync v${INSTALLED_VERSION} to ${PLUGIN_DIR}"
echo "Starter workspace ready at: ${STARTER_DIR}"
echo ""
echo "Next steps in Antigravity:"
echo "  1. Open ${STARTER_DIR} as your initial project folder in Antigravity (File -> Open Folder)."
echo "  2. Enable 'Brightspace Study Sync' in Antigravity's Plugins Manager."
echo "  3. Open a new chat and run /setup to connect NotebookLM, set your root Google Drive study folder, and link per-course projects."
