#!/bin/bash
# DOOM guy face animation
# Tick = 0.5s (ST_STRAIGHTFACECOUNT). Battery % plays the role of health:
#   pain level: >=80 -> 0, >=60 -> 1, >=40 -> 2, >=20 -> 3, else 4
#   on AC        -> god mode (STFGOD0)
#   plugging in  -> evil grin for 2s (ST_EVILGRINCOUNT = 2*TICRATE)
#   drop >= 20   -> ouch face (ST_MUCHPAIN = 20)
#   <= 2% + battery -> dead
. "$(dirname "$0")/../helpers/env.sh"
PIDFILE="$GEN/state/face_daemon.pid"

mkdir -p "$GEN/state"
if [ -f "$PIDFILE" ]; then
  oldpid=$(cat "$PIDFILE")
  [ -n "$oldpid" ] && kill "$oldpid" 2>/dev/null
fi
echo $$ > "$PIDFILE"

refresh_pmset() {
  local batt p
  batt=$(pmset -g batt)
  p=$(echo "$batt" | grep -Eo '[0-9]+%' | head -1 | tr -d '%')
  [ -n "$p" ] && pct=$p || pct=100
  chg=0
  echo "$batt" | grep -q "AC Power" && chg=1
}

read_state() {
  local p c
  [ -f "$GEN/state/battery" ] || return
  read -r p c < "$GEN/state/battery" || return
  case "$p" in ''|*[!0-9]*) return ;; esac
  case "$c" in 0|1) ;; *) return ;; esac
  pct=$p
  chg=$c
}

pain_level() {
  if   [ "$pct" -ge 80 ]; then pain=0
  elif [ "$pct" -ge 60 ]; then pain=1
  elif [ "$pct" -ge 40 ]; then pain=2
  elif [ "$pct" -ge 20 ]; then pain=3
  else pain=4; fi
}

pct=100 ; chg=0
refresh_pmset
prev_chg=$chg
prev_pct=$pct
grin_left=0
ouch_left=0
last_frame=""
tick=0

while :; do
  if [ $((tick % 60)) -eq 30 ]; then
    refresh_pmset
  else
    read_state
  fi

  if [ "$chg" -ne "$prev_chg" ]; then
    [ "$chg" -eq 1 ] && grin_left=4
    prev_chg=$chg
  fi
  if [ $((tick % 60)) -eq 30 ]; then
    if [ "$chg" -eq 0 ] && [ $((prev_pct - pct)) -ge 20 ]; then
      ouch_left=2
    fi
    prev_pct=$pct
  fi

  if [ $((tick % 60)) -eq 20 ]; then
    sketchybar --query doom.face >/dev/null 2>&1 || exit 0
  fi

  pain_level
  if [ "$pct" -le 2 ] && [ "$chg" -eq 0 ]; then
    frame="STFDEAD0"
  elif [ "$grin_left" -gt 0 ]; then
    frame="STFEVL$pain"
    grin_left=$((grin_left - 1))
  elif [ "$ouch_left" -gt 0 ]; then
    frame="STFOUCH$pain"
    ouch_left=$((ouch_left - 1))
  elif [ "$chg" -eq 1 ]; then
    frame="STFGOD0"
  else
    frame="STFST$pain$((RANDOM % 3))"
  fi

  if [ "$frame" != "$last_frame" ]; then
    sketchybar --set doom.face background.image="$GEN/faces/$frame.png"
    last_frame=$frame
  fi

  tick=$((tick + 1))
  sleep 0.5
done
