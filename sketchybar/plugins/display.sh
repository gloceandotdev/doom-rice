#!/bin/bash
. "$(dirname "$0")/../helpers/env.sh"

if [ "$("$PY" "$RENDER" ensure)" = "rebuilt" ]; then
  sketchybar --reload
fi
