#!/bin/bash
. "$(dirname "$0")/../helpers/env.sh"

if [ "${DOOM_TIME_FORMAT:-24}" = "12" ]; then
  now=$(date +%-I:%M)
else
  now=$(date +%H:%M)
fi

path=$("$PY" "$RENDER" time "$now") || exit 1
sketchybar --set "$NAME" background.image="$path"
