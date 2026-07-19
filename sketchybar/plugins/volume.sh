#!/bin/bash
. "$(dirname "$0")/../helpers/env.sh"

if [ -n "$INFO" ]; then
  vol="$INFO"
else
  vol=$(osascript -e 'output volume of (get volume settings)')
  muted=$(osascript -e 'output muted of (get volume settings)')
  [ "$muted" = "true" ] && vol=0
fi

path=$("$PY" "$RENDER" vol "$vol") || exit 1
sketchybar --set "$NAME" background.image="$path"
