#!/bin/bash
. "$(dirname "$0")/../helpers/env.sh"
STATE="$GEN/state"
mkdir -p "$STATE"

# CPU
ncpu=$(sysctl -n hw.ncpu)
cpu=$(ps -A -o %cpu= | awk -v n="$ncpu" '{s+=$1} END {c=int(s/n); if (c>100) c=100; print c}')

# RAM
ram=$(vm_stat | awk -v total="$(sysctl -n hw.memsize)" '
  /page size of/    {ps=$8}
  /Pages active/    {a=$3}
  /Pages wired/     {w=$4}
  /occupied by compressor/ {c=$5}
  END {gsub(/\./,"",a); gsub(/\./,"",w); gsub(/\./,"",c);
       print int((a+w+c)*ps/total*100)}')

# SSD
ssd=$(df -k /System/Volumes/Data | awk 'NR==2 {gsub(/%/,"",$5); print $5}')

# NET
now=$(date +%s)
bytes=$(netstat -ib | awk '$3 ~ /<Link/ && $1 != "lo0" {rx+=$7; tx+=$10} END {print rx+tx}')
net=0
if [ -f "$STATE/net" ]; then
  read -r pbytes pnow < "$STATE/net"
  dt=$((now - pnow))
  if [ "$dt" -gt 0 ] && [ "$bytes" -ge "$pbytes" ]; then
    net=$(( (bytes - pbytes) / dt / 1024 ))
  fi
fi
echo "$bytes $now" > "$STATE/net"

path=$("$PY" "$RENDER" stats "$cpu" "$ram" "$ssd" "$net") || exit 1
sketchybar --set "$NAME" background.image="$path"
