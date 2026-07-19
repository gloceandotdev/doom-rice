#!/bin/bash
. "$(dirname "$0")/../helpers/env.sh"

batt=$(pmset -g batt)
pct=$(echo "$batt" | grep -Eo '[0-9]+%' | head -1 | tr -d '%')
[ -z "$pct" ] && pct=100
chg=0
echo "$batt" | grep -q "AC Power" && chg=1

mkdir -p "$GEN/state"
echo "$pct $chg" > "$GEN/state/battery.tmp"
mv "$GEN/state/battery.tmp" "$GEN/state/battery"

path=$("$PY" "$RENDER" bat "$pct") || exit 1
sketchybar --set "$NAME" background.image="$path"
