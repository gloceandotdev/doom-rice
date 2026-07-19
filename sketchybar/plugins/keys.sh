#!/bin/bash
# Keycards: blue = Bluetooth device connected, yellow = wired ethernet up,
# red = VPN connected.
. "$(dirname "$0")/../helpers/env.sh"

b=0
n=$(system_profiler SPBluetoothDataType -json 2>/dev/null \
    | "$JQ" -r '.SPBluetoothDataType[0].device_connected // [] | length' 2>/dev/null)
[ -n "$n" ] && [ "$n" -gt 0 ] 2>/dev/null && b=1

y=0
wifi_dev=$(networksetup -listallhardwareports 2>/dev/null \
           | awk '/Hardware Port: Wi-Fi/{getline; print $2}')
for ifc in $(ifconfig -lu); do
  case "$ifc" in
    en*)
      [ "$ifc" = "$wifi_dev" ] && continue
      if ifconfig "$ifc" 2>/dev/null | grep -q "status: active" \
         && ifconfig "$ifc" 2>/dev/null | grep -q "inet "; then
        y=1
        break
      fi
      ;;
  esac
done

r=0
scutil --nc list 2>/dev/null | grep -q "(Connected)" && r=1

sketchybar --set "$NAME" background.image="$GEN/keys/keys_${b}${y}${r}.png"
