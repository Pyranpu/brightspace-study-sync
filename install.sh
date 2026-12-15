#!/usr/bin/env bash
set -euo pipefail

TARGET="${BRIGHTSPACE_INSTALL_TARGET:-antigravity}"
REF="${BRIGHTSPACE_INSTALL_REF:-main}"
while [ "$#" -gt 0 ]; do
  case "$1" in
    --target)
      if [ "$#" -lt 2 ]; then
        echo "Error: --target requires a value (antigravity, claude, or both)." >&2
        exit 1
      fi
      TARGET="$2"
      shift 2
      ;;
    --target=*)
      TARGET="${1#*=}"
      shift
      ;;
    --ref)
      if [ "$#" -lt 2 ]; then
        echo "Error: --ref requires a branch or tag name (e.g. v0.6.0)." >&2
        exit 1
      fi
      REF="$2"
      shift 2
      ;;
    --ref=*)
      REF="${1#*=}"
      shift
      ;;
    -h|--help)
      echo "Usage: install.sh [--target antigravity|claude|both] [--ref main|v0.6.0]"
      exit 0
      ;;
    *)
      echo "Error: Unknown argument '$1'. Expected --target antigravity|claude|both [--ref <ref>]." >&2
      exit 1
      ;;
  esac
done

TARGET="$(printf '%s' "${TARGET}" | tr '[:upper:]' '[:lower:]')"
case "${TARGET}" in
  antigravity|claude|both) ;;
  *)
    echo "Error: Invalid target '${TARGET}'. Expected antigravity, claude, or both." >&2
    exit 1
    ;;
esac

REPO_URL="https://github.com/Pyranpu/brightspace-study-sync.git"
case "${REF}" in
  v[0-9]*)
    TAR_URL="https://github.com/Pyranpu/brightspace-study-sync/archive/refs/tags/${REF}.tar.gz"
    ;;
  *)
    TAR_URL="https://github.com/Pyranpu/brightspace-study-sync/archive/refs/heads/${REF}.tar.gz"
    ;;
esac

LOCAL_SOURCE_DIR="${BRIGHTSPACE_LOCAL_SOURCE_DIR:-}"
PLUGIN_DIR="${BRIGHTSPACE_PLUGIN_DIR:-${HOME}/.gemini/config/plugins/brightspace-study-sync}"
CLAUDE_PLUGIN_DIR="${BRIGHTSPACE_CLAUDE_PLUGIN_DIR:-${HOME}/.claude/brightspace-study-sync}"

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

sync_staged_dir() {
  local stage_dir="$1"
  local target_dir="$2"
  "${PY_CMD}" - "${stage_dir}" "${target_dir}" <<'EOF'
import json
import os
import shutil
import sys
from pathlib import Path

stage_dir = Path(sys.argv[1]).resolve()
target_dir = Path(sys.argv[2]).resolve()

pj = stage_dir / "plugin.json"
if not pj.is_file():
    raise SystemExit(f"Error: missing plugin.json in staged directory {stage_dir}")
parsed = json.loads(pj.read_text(encoding="utf-8"))
if not parsed.get("name") or not parsed.get("version"):
    raise SystemExit("Error: invalid plugin.json metadata")

target_dir.mkdir(parents=True, exist_ok=True)
skip_top = {".git", ".brightspace-sync", ".sync_staging", "node_modules", "__pycache__"}
preserve_top = {".git", ".brightspace-sync", ".sync_staging", "node_modules"}

staged_rels = set()
for src_file in stage_dir.rglob("*"):
    if not src_file.is_file():
        continue
    rel = src_file.relative_to(stage_dir)
    if rel.parts[0] in skip_top or "__pycache__" in rel.parts or src_file.suffix == ".pyc":
        continue
    rel_str = rel.as_posix()
    staged_rels.add(rel_str)
    dst_file = target_dir / rel
    dst_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_file, dst_file)

for existing in list(target_dir.rglob("*")):
    if not existing.is_file():
        continue
    rel = existing.relative_to(target_dir)
    if rel.parts[0] in preserve_top:
        continue
    if rel.as_posix() not in staged_rels:
        existing.unlink(missing_ok=True)

legacy_cmds = target_dir / "extensions" / "claude-code" / ".claude" / "commands"
if legacy_cmds.is_dir():
    shutil.rmtree(legacy_cmds, ignore_errors=True)
EOF
}

install_repo_to_dir() {
  local target_dir="$1"
  mkdir -p "$(dirname "${target_dir}")"

  if [ -n "${LOCAL_SOURCE_DIR}" ]; then
    if [ ! -d "${LOCAL_SOURCE_DIR}" ]; then
      echo "Error: BRIGHTSPACE_LOCAL_SOURCE_DIR does not exist: ${LOCAL_SOURCE_DIR}" >&2
      exit 1
    fi
    echo "Installing brightspace-study-sync from local source ${LOCAL_SOURCE_DIR}..."
    sync_staged_dir "${LOCAL_SOURCE_DIR}" "${target_dir}"
    return
  fi

  local updated_via_git=0
  if [ -L "${target_dir}" ]; then
    echo "Removing symlink at ${target_dir}..."
    rm -f "${target_dir}"
  elif [ -d "${target_dir}/.git" ] && [ "${HAS_GIT}" -eq 1 ] && [ "${REF}" = "main" ]; then
    echo "Updating existing brightspace-study-sync installation at ${target_dir}..."
    git -C "${target_dir}" checkout -- mcp_config.json >/dev/null 2>&1 || true
    if git -C "${target_dir}" pull --ff-only; then
      updated_via_git=1
    fi
  elif [ -e "${target_dir}" ] && [ ! -f "${target_dir}/plugin.json" ]; then
    local backup_dir="${target_dir}.bak-$(date +%Y%m%d%H%M%S)"
    echo "Moving existing non-plugin folder aside to ${backup_dir}..."
    mv "${target_dir}" "${backup_dir}"
  fi

  if [ "${updated_via_git}" -eq 0 ]; then
    local cloned=0
    if [ ! -e "${target_dir}" ] && [ "${HAS_GIT}" -eq 1 ] && [ "${REF}" = "main" ]; then
      echo "Cloning brightspace-study-sync into ${target_dir}..."
      if git clone "${REPO_URL}" "${target_dir}"; then
        cloned=1
      else
        echo "git clone failed; falling back to GitHub tarball..."
        rm -rf "${target_dir}"
      fi
    fi
    if [ "${cloned}" -eq 0 ]; then
      if ! command -v curl >/dev/null 2>&1 || ! command -v tar >/dev/null 2>&1; then
        echo "Error: curl and tar fallback is unavailable." >&2
        exit 1
      fi
      echo "Downloading brightspace-study-sync (${REF}) archive into ${target_dir}..."
      local tmp_root extracted
      tmp_root="$(mktemp -d)"
      if ! (curl -fsSL "${TAR_URL}" -o "${tmp_root}/src.tar.gz" && tar -xzf "${tmp_root}/src.tar.gz" -C "${tmp_root}"); then
        rm -rf "${tmp_root}"
        exit 1
      fi
      extracted="$(find "${tmp_root}" -mindepth 1 -maxdepth 2 -name plugin.json -exec dirname {} \; | head -n 1)"
      if [ -z "${extracted}" ]; then
        rm -rf "${tmp_root}"
        echo "Error: extracted archive is missing plugin.json." >&2
        exit 1
      fi
      sync_staged_dir "${extracted}" "${target_dir}"
      rm -rf "${tmp_root}"
    fi
  fi
}

INSTALLED_VERSION="unknown"

if [ "${TARGET}" = "antigravity" ] || [ "${TARGET}" = "both" ]; then
  install_repo_to_dir "${PLUGIN_DIR}"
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
  if [ -f "${PLUGIN_DIR}/plugin.json" ]; then
    INSTALLED_VERSION="$("${PY_CMD}" - "${PLUGIN_DIR}/plugin.json" <<'EOF'
import json, sys
from pathlib import Path
print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("version", "unknown"))
EOF
)"
  fi
fi

if [ "${TARGET}" = "claude" ] || [ "${TARGET}" = "both" ]; then
  install_repo_to_dir "${CLAUDE_PLUGIN_DIR}"
  "${PY_CMD}" - "${CLAUDE_PLUGIN_DIR}" "${HOME}/.claude" "${PY_CMD}" <<'EOF'
import shutil
import sys
from pathlib import Path

plugin_dir = Path(sys.argv[1])
claude_user_dir = Path(sys.argv[2])
py_cmd = sys.argv[3]
plugin_posix = plugin_dir.as_posix()

skills_dst = claude_user_dir / "skills"
skills_dst.mkdir(parents=True, exist_ok=True)
for skill_root in (plugin_dir / "skills", plugin_dir / "extensions" / "claude-code" / "skills"):
    if not skill_root.is_dir():
        continue
    for skill_dir in skill_root.iterdir():
        if not skill_dir.is_dir():
            continue
        dst_dir = skills_dst / skill_dir.name
        shutil.copytree(skill_dir, dst_dir, dirs_exist_ok=True)
        skill_md = dst_dir / "SKILL.md"
        if skill_md.is_file():
            content = skill_md.read_text(encoding="utf-8").replace("${CLAUDE_PLUGIN_ROOT}", plugin_posix)
            if py_cmd != "python":
                content = content.replace('python "', f'{py_cmd} "')
            skill_md.write_text(content, encoding="utf-8")

agents_src = plugin_dir / "extensions" / "claude-code" / ".claude" / "agents"
if agents_src.is_dir():
    agents_dst = claude_user_dir / "agents"
    agents_dst.mkdir(parents=True, exist_ok=True)
    for tmpl in agents_src.glob("*.md"):
        content = tmpl.read_text(encoding="utf-8").replace("${CLAUDE_PLUGIN_ROOT}", plugin_posix)
        if py_cmd != "python":
            content = content.replace('python "', f'{py_cmd} "')
        (agents_dst / tmpl.name).write_text(content, encoding="utf-8")
EOF

  if command -v claude >/dev/null 2>&1 && [ -z "${BRIGHTSPACE_SKIP_CLAUDE_CLI:-}" ]; then
    claude plugin validate "${CLAUDE_PLUGIN_DIR}" --strict --json >/dev/null 2>&1 || true
  fi

  if [ "${INSTALLED_VERSION}" = "unknown" ] && [ -f "${CLAUDE_PLUGIN_DIR}/plugin.json" ]; then
    INSTALLED_VERSION="$("${PY_CMD}" - "${CLAUDE_PLUGIN_DIR}/plugin.json" <<'EOF'
import json, sys
from pathlib import Path
print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("version", "unknown"))
EOF
)"
  fi
fi

STARTER_DIR="${HOME}/Documents/Brightspace-Courses"
mkdir -p "${STARTER_DIR}"

echo ""
if [ "${TARGET}" = "antigravity" ] || [ "${TARGET}" = "both" ]; then
  echo "Installed Brightspace Study Sync v${INSTALLED_VERSION} (Antigravity) to ${PLUGIN_DIR}"
fi
if [ "${TARGET}" = "claude" ] || [ "${TARGET}" = "both" ]; then
  echo "Installed Brightspace Study Sync v${INSTALLED_VERSION} (Claude Code) to ${CLAUDE_PLUGIN_DIR}"
  echo "Installed global Claude Code skills & agents into ${HOME}/.claude"
fi
echo "Starter workspace ready at: ${STARTER_DIR}"
echo ""
if [ "${TARGET}" = "antigravity" ] || [ "${TARGET}" = "both" ]; then
  echo "Next steps in Antigravity:"
  echo "  1. Open ${STARTER_DIR} as your initial project folder in Antigravity (File -> Open Folder)."
  echo "  2. Enable 'Brightspace Study Sync' in Antigravity's Plugins Manager."
  echo "  3. Open a new chat and run /setup to connect NotebookLM, set your root Google Drive study folder, and link per-course projects."
fi
if [ "${TARGET}" = "claude" ] || [ "${TARGET}" = "both" ]; then
  echo "Next steps in Claude Code:"
  echo "  1. Recommended native marketplace install inside Claude Code:"
  echo "     /plugin marketplace add Pyranpu/brightspace-study-sync"
  echo "     /plugin install brightspace-study-sync@brightspace-study-sync"
  echo "  2. Or start 'claude' in ${STARTER_DIR} and run /course-init to create a <COURSE_CODE> workspace."
fi
