# Shared environment for all DOOM bar scripts
# Source with:  . "$(dirname "$0")/../helpers/env.sh", or from sketchybarrc

DOOM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GEN="$DOOM_DIR/gen"
RENDER="$DOOM_DIR/helpers/render.py"

if [ -f "$DOOM_DIR/doom.conf" ]; then
  source "$DOOM_DIR/doom.conf"
fi

PY="${DOOM_PYTHON:-}"
if [ -z "$PY" ]; then
  if [ -x /opt/homebrew/bin/python3 ]; then
    PY=/opt/homebrew/bin/python3
  else
    PY="$(command -v python3 || echo python3)"
  fi
fi

JQ="${DOOM_JQ:-}"
if [ -z "$JQ" ]; then
  if [ -x /opt/homebrew/bin/jq ]; then
    JQ=/opt/homebrew/bin/jq
  else
    JQ="$(command -v jq || echo jq)"
  fi
fi

:
