#!/usr/bin/env bash
set -euo pipefail

TARGET="${BRIGHTSPACE_INSTALL_TARGET:-antigravity}"
REF="${BRIGHTSPACE_INSTALL_REF:-main}"
COURSES_ROOT="${BRIGHTSPACE_COURSES_ROOT:-}"
INSTALL_DIR="${BRIGHTSPACE_STANDALONE_DIR:-}"
INSTALL_AUTOSTART=0
OPEN_BROWSER=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --target)
      if [ "$#" -lt 2 ]; then
        echo "Error: --target requires a value (antigravity, claude, both, or standalone)." >&2
        exit 1
      fi
      TARGET="$2"
      shift 2
      ;;
    --target=*)
      TARGET="${1#*=}"
      shift
      ;;
    --install-dir)
      if [ "$#" -lt 2 ]; then
        echo "Error: --install-dir requires a directory path." >&2
        exit 1
      fi
      INSTALL_DIR="$2"
      shift 2
      ;;
    --install-dir=*)
      INSTALL_DIR="${1#*=}"
      shift
      ;;
    --install-autostart)
      INSTALL_AUTOSTART=1
      shift
      ;;
    --open)
      OPEN_BROWSER=1
      shift
      ;;
    --ref)
      if [ "$#" -lt 2 ]; then
        echo "Error: --ref requires a branch or tag name (e.g. v0.8.4)." >&2
        exit 1
      fi
      REF="$2"
      shift 2
      ;;
    --ref=*)
      REF="${1#*=}"
      shift
      ;;
    --courses-root)
      if [ "$#" -lt 2 ]; then
        echo "Error: --courses-root requires a directory path." >&2
        exit 1
      fi
      COURSES_ROOT="$2"
      shift 2
      ;;
    --courses-root=*)
      COURSES_ROOT="${1#*=}"
      shift
      ;;
    -h|--help)
      echo "Usage: install.sh [--target antigravity|claude|both|standalone] [--ref main|v0.8.4] [--courses-root <path>] [--install-dir <path>] [--install-autostart] [--open]"
      exit 0
      ;;
    *)
      echo "Error: Unknown argument '$1'. Expected --target antigravity|claude|both|standalone [--ref <ref>]." >&2
      exit 1
      ;;
  esac
done

TARGET="$(printf '%s' "${TARGET}" | tr '[:upper:]' '[:lower:]')"
case "${TARGET}" in
  antigravity|claude|both|standalone) ;;
  *)
    echo "Error: Invalid target '${TARGET}'. Expected antigravity, claude, both, or standalone." >&2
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
STANDALONE_DIR="${INSTALL_DIR:-${HOME}/.brightspace-study-sync}"

PY_CMD=""
PY_VERSION="3.10+"
for cand in python3 python; do
  if command -v "${cand}" >/dev/null 2>&1; then
    if ver_out="$("${cand}" -c "import sys; assert sys.version_info >= (3, 10); print('.'.join(map(str, sys.version_info[:3])))" 2>/dev/null)"; then
      PY_CMD="${cand}"
      PY_VERSION="${ver_out}"
      break
    fi
  fi
done
if [ -z "${PY_CMD}" ]; then
  echo "Error: Python 3.10+ is required on PATH." >&2
  exit 1
fi

HAS_PYTHON_DOCX=0
if "${PY_CMD}" -c "import docx" >/dev/null 2>&1; then
  HAS_PYTHON_DOCX=1
else
  echo "Installing python-docx for Markdown-to-DOCX compilation..."
  if "${PY_CMD}" -m pip install --quiet python-docx >/dev/null 2>&1 && "${PY_CMD}" -c "import docx" >/dev/null 2>&1; then
    HAS_PYTHON_DOCX=1
  fi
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
    git -C "${target_dir}" checkout -- mcp_config.json .mcp.json hooks/hooks.json >/dev/null 2>&1 || true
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
import json
import shutil
import sys
from pathlib import Path

plugin_dir = Path(sys.argv[1])
claude_user_dir = Path(sys.argv[2])
py_cmd = sys.argv[3]
plugin_posix = plugin_dir.as_posix()

if py_cmd != "python":
    for mcp_rel in (".mcp.json", "mcp_config.json"):
        mcp_path = plugin_dir / mcp_rel
        if mcp_path.is_file():
            try:
                mcp_data = json.loads(mcp_path.read_text(encoding="utf-8"))
                sp = mcp_data.get("mcpServers", {}).get("study_panel")
                if isinstance(sp, dict) and sp.get("command") == "python":
                    sp["command"] = py_cmd
                    mcp_path.write_text(json.dumps(mcp_data, indent=2) + "\n", encoding="utf-8")
            except (OSError, ValueError):
                pass
    hooks_path = plugin_dir / "hooks" / "hooks.json"
    if hooks_path.is_file():
        try:
            raw_hooks = hooks_path.read_text(encoding="utf-8")
            quoted_py = f'\\"{py_cmd}\\"' if " " in py_cmd else py_cmd
            updated_hooks = raw_hooks.replace('"command": "python -X utf8', f'"command": "{quoted_py} -X utf8')
            if updated_hooks != raw_hooks:
                hooks_path.write_text(updated_hooks, encoding="utf-8")
        except OSError:
            pass

skills_dst = claude_user_dir / "skills"
skills_dst.mkdir(parents=True, exist_ok=True)
skill_roots = [plugin_dir / "skills"]
ext_root = plugin_dir / "extensions"
if ext_root.is_dir():
    for ext_dir in sorted(ext_root.iterdir()):
        if not ext_dir.is_dir() or ext_dir.name.startswith("_"):
            continue
        ext_skills = ext_dir / "skills"
        if not ext_skills.is_dir():
            continue
        include_ext = True
        ext_manifest = ext_dir / "extension.json"
        if ext_manifest.is_file():
            try:
                m = json.loads(ext_manifest.read_text(encoding="utf-8"))
                if m.get("default_enabled") is False:
                    include_ext = False
            except (OSError, ValueError):
                pass
        if include_ext:
            skill_roots.append(ext_skills)
for skill_root in skill_roots:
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

agents_src = plugin_dir / "agents"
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

if [ "${TARGET}" = "standalone" ]; then
  install_repo_to_dir "${STANDALONE_DIR}"
  if [ "${INSTALLED_VERSION}" = "unknown" ] && [ -f "${STANDALONE_DIR}/plugin.json" ]; then
    INSTALLED_VERSION="$("${PY_CMD}" - "${STANDALONE_DIR}/plugin.json" <<'EOF'
import json, sys
from pathlib import Path
print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("version", "unknown"))
EOF
)"
  fi
fi

HAS_CUSTOM_COURSES_ROOT=0
STARTER_DIR="${COURSES_ROOT}"
if [ -n "${STARTER_DIR}" ]; then
  HAS_CUSTOM_COURSES_ROOT=1
elif [ -n "${BRIGHTSPACE_COURSES_ROOT:-}" ]; then
  STARTER_DIR="${BRIGHTSPACE_COURSES_ROOT}"
  HAS_CUSTOM_COURSES_ROOT=1
elif [ -f "${HOME}/.brightspace-study-sync/profile.json" ]; then
  STARTER_DIR="$("${PY_CMD}" - "${HOME}/.brightspace-study-sync/profile.json" <<'EOF'
import json, sys
from pathlib import Path
try:
    print(str(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("courses_root") or "").strip())
except Exception:
    print("")
EOF
)"
  if [ -n "${STARTER_DIR}" ]; then
    HAS_CUSTOM_COURSES_ROOT=1
  fi
fi
if [ -z "${STARTER_DIR}" ]; then
  STARTER_DIR="${HOME}/Downloads"
fi
if [ "${HAS_CUSTOM_COURSES_ROOT}" -eq 1 ]; then
  mkdir -p "${STARTER_DIR}"
fi

SKILL_SEARCH_DIR="${PLUGIN_DIR}/skills"
if [ "${TARGET}" = "claude" ]; then
  SKILL_SEARCH_DIR="${CLAUDE_PLUGIN_DIR}/skills"
elif [ "${TARGET}" = "standalone" ]; then
  SKILL_SEARCH_DIR="${STANDALONE_DIR}/skills"
fi
SKILL_COUNT=0
if [ -d "${SKILL_SEARCH_DIR}" ]; then
  SKILL_COUNT="$(find "${SKILL_SEARCH_DIR}" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
fi

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  C_CYAN='\033[0;36m'
  C_YELLOW='\033[1;33m'
  C_MAGENTA='\033[0;35m'
  C_GREEN='\033[0;32m'
  C_GRAY='\033[0;90m'
  C_WHITE='\033[1;37m'
  C_RESET='\033[0m'
else
  C_CYAN=''
  C_YELLOW=''
  C_MAGENTA=''
  C_GREEN=''
  C_GRAY=''
  C_WHITE=''
  C_RESET=''
fi

echo ""
printf "${C_CYAN}      .--------.     ${C_YELLOW}BRIGHTSPACE STUDY SYNC ${C_MAGENTA}v%s${C_RESET}\n" "${INSTALLED_VERSION}"
printf "${C_CYAN}     / .------. \\    ${C_WHITE}Books synced. Deadlines tamed.${C_RESET}\n"
printf "${C_CYAN}    / /  (oo)  \\ \\   ${C_GRAY}------------------------------------${C_RESET}\n"
if [ "${HAS_PYTHON_DOCX}" -eq 1 ]; then
  printf "${C_CYAN}    | |  (__)  | |   ${C_GREEN}[OK] ${C_WHITE}Python %s + python-docx ready${C_RESET}\n" "${PY_VERSION}"
else
  printf "${C_CYAN}    | |  (__)  | |   ${C_GREEN}[OK] ${C_WHITE}Python %s verified${C_RESET}\n" "${PY_VERSION}"
fi
if [ "${TARGET}" = "antigravity" ] || [ "${TARGET}" = "both" ]; then
  printf "${C_CYAN}    | | /====\\ | |   ${C_GREEN}[OK] ${C_WHITE}Study Panel MCP ready${C_RESET}\n"
else
  printf "${C_CYAN}    | | /====\\ | |   ${C_GREEN}[OK] ${C_WHITE}Claude Code skills ready${C_RESET}\n"
fi
printf "${C_CYAN}    \\_\\/______\\/_/   ${C_GREEN}[OK] ${C_WHITE}%s skills installed${C_RESET}\n" "${SKILL_COUNT}"
printf "${C_CYAN}       |______|      ${C_GREEN}[OK] ${C_WHITE}Starter workspace ready${C_RESET}\n"
echo ""
if [ "${HAS_PYTHON_DOCX}" -ne 1 ]; then
  printf "${C_YELLOW}[!] Optional DOCX compiler dependency 'python-docx' could not be installed automatically.${C_RESET}\n"
  printf "${C_GRAY}    To enable Markdown-to-DOCX compilation, run: %s -m pip install python-docx${C_RESET}\n\n" "${PY_CMD}"
fi
if [ "${TARGET}" = "antigravity" ] || [ "${TARGET}" = "both" ]; then
  HAS_ANTIGRAVITY=0
  if [ -d "${HOME}/.gemini/antigravity" ] || [ -d "/Applications/Antigravity.app" ] || [ -d "${HOME}/Applications/Antigravity.app" ] || command -v agy >/dev/null 2>&1; then
    HAS_ANTIGRAVITY=1
  fi
  if [ "${HAS_ANTIGRAVITY}" -ne 1 ]; then
    printf "${C_YELLOW}[!] Google Antigravity App was not detected on this machine yet.${C_RESET}\n"
    printf "${C_CYAN}    Download free Antigravity App: %s${C_RESET}\n" "https://antigravity.google/download/"
    printf "${C_GRAY}    Sign in with Continue with Google (personal Gmail recommended).${C_RESET}\n\n"
  fi
  printf "${C_YELLOW}Next in Antigravity:${C_RESET}\n"
  printf "${C_WHITE}  1. Reload (or open) Antigravity App${C_RESET}\n"
  printf "${C_WHITE}  2. Open Customizations / Plugins (Installed) and enable 'Brightspace Study Sync'${C_RESET}\n"
  printf "${C_WHITE}  3. Start a new chat right away (no project folder needed) and paste /setup as the first line${C_RESET}\n"
fi
if [ "${TARGET}" = "claude" ] || [ "${TARGET}" = "both" ]; then
  CLAUDE_LAUNCHER_SH="${CLAUDE_PLUGIN_DIR}/start-study-panel.sh"
  CLAUDE_SERVER_PY="${CLAUDE_PLUGIN_DIR}/scripts/study_panel_mcp.py"
  cat > "${CLAUDE_LAUNCHER_SH}" <<EOF
#!/usr/bin/env bash
exec "${PY_CMD}" "${CLAUDE_SERVER_PY}" --serve --courses-root "${STARTER_DIR}" "\$@"
EOF
  chmod +x "${CLAUDE_LAUNCHER_SH}"
  printf "${C_YELLOW}Next in Claude Code & Claude Desktop:${C_RESET}\n"
  printf "${C_CYAN}  1. Skills ready  : ${C_WHITE}Synced to ~/.claude/skills/ (or /plugin marketplace add Pyranpu/brightspace-study-sync)${C_RESET}\n"
  printf "${C_CYAN}  2. Study Panel   : ${C_WHITE}%s --open  (opens http://127.0.0.1:9495)${C_RESET}\n" "${CLAUDE_LAUNCHER_SH}"
  printf "${C_CYAN}  3. Chrome Bridge : ${C_WHITE}Optional Load unpacked -> %s/extensions/chrome-brightspace-bridge/chrome-extension${C_RESET}\n" "${CLAUDE_PLUGIN_DIR}"
  printf "${C_CYAN}  4. Start Claude  : ${C_WHITE}Run claude (no folder needed; ~/Downloads default), then /course-init or /setup${C_RESET}\n"
fi
if [ "${TARGET}" = "standalone" ]; then
  LAUNCHER_SH="${STANDALONE_DIR}/start-study-panel.sh"
  SERVER_PY="${STANDALONE_DIR}/scripts/study_panel_mcp.py"
  cat > "${LAUNCHER_SH}" <<EOF
#!/usr/bin/env bash
exec "${PY_CMD}" "${SERVER_PY}" --serve --courses-root "${STARTER_DIR}" "\$@"
EOF
  chmod +x "${LAUNCHER_SH}"

  if [ "${INSTALL_AUTOSTART}" -eq 1 ]; then
    OS_NAME="$(uname -s)"
    if [ "${OS_NAME}" = "Darwin" ]; then
      PLIST_DIR="${HOME}/Library/LaunchAgents"
      mkdir -p "${PLIST_DIR}"
      PLIST_FILE="${PLIST_DIR}/com.brightspace.studypanel.plist"
      cat > "${PLIST_FILE}" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.brightspace.studypanel</string>
  <key>ProgramArguments</key>
  <array>
    <string>${PY_CMD}</string>
    <string>${SERVER_PY}</string>
    <string>--serve</string>
    <string>--courses-root</string>
    <string>${STARTER_DIR}</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict>
</plist>
EOF
      printf "${C_GREEN}  [OK] launchd agent written: %s${C_RESET}\n" "${PLIST_FILE}"
    else
      SYSTEMD_DIR="${HOME}/.config/systemd/user"
      mkdir -p "${SYSTEMD_DIR}"
      UNIT_FILE="${SYSTEMD_DIR}/brightspace-study-panel.service"
      cat > "${UNIT_FILE}" <<EOF
[Unit]
Description=Brightspace Study Panel Standalone Server
After=network.target

[Service]
ExecStart=${PY_CMD} ${SERVER_PY} --serve --courses-root ${STARTER_DIR}
Restart=on-failure

[Install]
WantedBy=default.target
EOF
      printf "${C_GREEN}  [OK] systemd user unit written: %s${C_RESET}\n" "${UNIT_FILE}"
    fi
  fi

  printf "${C_YELLOW}Next in Standalone Browser Mode:${C_RESET}\n"
  printf "${C_CYAN}  1. Start server : ${C_WHITE}%s --open${C_RESET}\n" "${LAUNCHER_SH}"
  printf "${C_CYAN}  2. Dashboard URL: ${C_WHITE}http://127.0.0.1:9495${C_RESET}\n"
  if [ "${OPEN_BROWSER}" -eq 1 ]; then
    nohup "${PY_CMD}" "${SERVER_PY}" --serve --courses-root "${STARTER_DIR}" --open >/dev/null 2>&1 &
    printf "${C_GREEN}  [OK] Started standalone server and opened http://127.0.0.1:9495${C_RESET}\n"
  fi
fi
echo ""
printf "${C_GRAY}  Python   : %s${C_RESET}\n" "${PY_CMD}"
if [ "${TARGET}" = "antigravity" ] || [ "${TARGET}" = "both" ]; then
  printf "${C_GRAY}  Plugin   : %s${C_RESET}\n" "${PLUGIN_DIR}"
fi
if [ "${TARGET}" = "claude" ] || [ "${TARGET}" = "both" ]; then
  printf "${C_GRAY}  Claude   : %s${C_RESET}\n" "${CLAUDE_PLUGIN_DIR}"
fi
if [ "${TARGET}" = "standalone" ]; then
  printf "${C_GRAY}  Standalone: %s${C_RESET}\n" "${STANDALONE_DIR}"
fi
printf "${C_GRAY}  Courses  : %s${C_RESET}\n" "${STARTER_DIR}"
