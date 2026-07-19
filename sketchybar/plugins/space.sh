#!/bin/bash
. "$(dirname "$0")/../helpers/env.sh"
SID="${NAME##*.}"

if [ "$SELECTED" = "true" ]; then
  if [ "$SID" -le 6 ]; then
    sketchybar --set doom.space background.image="$GEN/space/space_$SID.png"
  else
    sketchybar --set doom.space background.image="$GEN/space/space_0.png"
  fi
fi
