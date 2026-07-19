#!/bin/bash
# Remove the DOOM rice symlinks and restore the most recent backups.
set -e
REPO="$(cd "$(dirname "$0")" && pwd)"
COMPONENTS="sketchybar yabai borders ghostty skhd"

echo "uninstalling DOOM rice..."
for c in $COMPONENTS; do
  target="$HOME/.config/$c"
  if [ -L "$target" ] && [ "$(readlink "$target")" = "$REPO/$c" ]; then
    rm "$target"
  fi
  backup="$(ls -d "$target".backup-* 2>/dev/null | sort | tail -1 || true)"
  if [ -n "$backup" ] && [ ! -e "$target" ]; then
    mv "$backup" "$target"
    echo "  $c: restored $(basename "$backup")"
  fi
done

# fish
FISH="$HOME/.config/fish"
if [ -d "$FISH" ]; then
  [ -L "$FISH/conf.d/zz-doom.fish" ] && rm "$FISH/conf.d/zz-doom.fish"
  [ -L "$FISH/functions/fish_prompt.fish" ] && rm "$FISH/functions/fish_prompt.fish"
  pbackup="$(ls "$FISH/functions/fish_prompt.fish.backup-"* 2>/dev/null | sort | tail -1 || true)"
  [ -n "$pbackup" ] && mv "$pbackup" "$FISH/functions/fish_prompt.fish"
  [ -f "$FISH/config.fish" ] && sed -i '' 's/^# doom-rice: //' "$FISH/config.fish"
  echo "  fish: restored"
fi

# restore dark-notify
DN="$HOME/Library/LaunchAgents/com.user.dark-notify.plist"
if [ -f "$DN.doom-disabled" ]; then
  mv "$DN.doom-disabled" "$DN"
  launchctl load "$DN" 2>/dev/null || true
  echo "  dark-notify: restored"
fi

# services
brew services stop borders >/dev/null 2>&1 || true
pkill -x borders 2>/dev/null || true

for plist in "$HOME"/Library/LaunchAgents/*yabai*.plist; do
  [ -f "$plist" ] || continue
  launchctl kickstart -k "gui/$(id -u)/$(basename "$plist" .plist)" 2>/dev/null && break
done

pgrep -x skhd >/dev/null 2>&1 && { skhd --restart-service 2>/dev/null || pkill -x skhd || true; }

pgrep -x sketchybar >/dev/null && sketchybar --reload || true
echo "DOOM rice uninstalled."
