#!/bin/bash
# DOOM guy face animation
# Tick = 0.5s (ST_STRAIGHTFACECOUNT). Battery % plays the role of health:
#   pain level: >=80 -> 0, >=60 -> 1, >=40 -> 2, >=20 -> 3, else 4
#   on AC        -> god mode (STFGOD0)
#   plugging in  -> evil grin for 2s (ST_EVILGRINCOUNT = 2*TICRATE)
#   drop >= 20   -> ouch face (ST_MUCHPAIN = 20)
#   <= 2% + battery -> dead
# Resting face (no override active) depends on DOOM_FACE_MODE in doom.conf:
#   game: glances around randomly, like the real game (default)
#   follow: turns his head toward the mouse cursor, like xeyes (see mouse_dir.py)
. "$(dirname "$0")/../helpers/env.sh"
PIDFILE="$GEN/state/face_daemon.pid"
FACE_MODE="${DOOM_FACE_MODE:-game}"

mkdir -p "$GEN/state"
if [ -f "$PIDFILE" ]; then
  oldpid=$(cat "$PIDFILE")
  [ -n "$oldpid" ] && kill "$oldpid" 2>/dev/null
fi
echo $$ > "$PIDFILE"

MOUSE_PID=""
trap '[ -n "$MOUSE_PID" ] && kill "$MOUSE_PID" 2>/dev/null' EXIT
if [ "$FACE_MODE" = "follow" ]; then
  echo C > "$GEN/state/mouse_dir"
  "$PY" "$(dirname "$0")/mouse_dir.py" "${DOOM_POSITION:-bottom}" &
  MOUSE_PID=$!
fi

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

set_face() {
  if [ "$1" != "$last_frame" ]; then
    sketchybar --set doom.face background.image="$GEN/faces/$1.png"
    last_frame=$1
  fi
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
    set_face "STFDEAD0"; sleep 0.5
  elif [ "$grin_left" -gt 0 ]; then
    set_face "STFEVL$pain"; grin_left=$((grin_left - 1)); sleep 0.5
  elif [ "$ouch_left" -gt 0 ]; then
    set_face "STFOUCH$pain"; ouch_left=$((ouch_left - 1)); sleep 0.5
  elif [ "$chg" -eq 1 ]; then
    set_face "STFGOD0"; sleep 0.5
  elif [ "$FACE_MODE" = "follow" ]; then
    for _ in 1 2 3 4 5; do
      case "$(cat "$GEN/state/mouse_dir" 2>/dev/null)" in
        LL) set_face "STFTL${pain}0" ;;   # far left
        L)  set_face "STFST${pain}2" ;;   # glance left
        R)  set_face "STFST${pain}0" ;;   # glance righ
        RR) set_face "STFTR${pain}0" ;;   # far right
        *)  set_face "STFST${pain}1" ;;   # straight
      esac
      sleep 0.1
    done
  else
    set_face "STFST$pain$((RANDOM % 3))"; sleep 0.5
  fi

  tick=$((tick + 1))
done
