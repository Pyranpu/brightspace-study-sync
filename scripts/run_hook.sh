#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
PY_BIN=""

check_py() {
  cand="$1"
  [ -n "$cand" ] || return 1
  command -v "$cand" >/dev/null 2>&1 || return 1
  if [ "$cand" = "py" ]; then
    "$cand" -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1
  else
    "$cand" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1
  fi
}

if [ -n "${CLAUDE_PLUGIN_OPTION_PYTHON_BIN:-}" ] && check_py "$CLAUDE_PLUGIN_OPTION_PYTHON_BIN"; then
  PY_BIN="$CLAUDE_PLUGIN_OPTION_PYTHON_BIN"
else
  for cand in python3 python py; do
    if check_py "$cand"; then
      PY_BIN="$cand"
      break
    fi
  done
fi

if [ -z "$PY_BIN" ]; then
  echo "brightspace-study-sync hook error: Python 3.10+ interpreter not found." >&2
  exit 1
fi

if [ "$PY_BIN" = "py" ]; then
  exec py -3 "$SCRIPT_DIR/claude_hooks.py" "$@"
fi
exec "$PY_BIN" "$SCRIPT_DIR/claude_hooks.py" "$@"
