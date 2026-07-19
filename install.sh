#!/bin/bash
# DOOM rice installer
# Existing configs are backed up to ~/.config/<name>.backup-<stamp>
# uninstall.sh restores them.

set -e
REPO="$(cd "$(dirname "$0")" && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
COMPONENTS="sketchybar yabai borders ghostty skhd"

link() {
  local name="$1" target="$HOME/.config/$1"
  if [ -L "$target" ]; then
    rm "$target"
  elif [ -e "$target" ]; then
    mv "$target" "$target.backup-$STAMP"
    echo "  $name: existing config backed up to $target.backup-$STAMP"
  fi
  ln -s "$REPO/$name" "$target"
  echo "  $name: linked"
}

echo "installing DOOM rice..."
mkdir -p "$HOME/.config"
for c in $COMPONENTS; do link "$c"; done

# sketchybar
. "$REPO/sketchybar/helpers/env.sh"
"$PY" -c "import PIL" 2>/dev/null || {
  echo "error: Pillow not found for $PY - run: $PY -m pip install pillow" >&2
  exit 1
}
"$PY" "$RENDER" ensure >/dev/null
if pgrep -x sketchybar >/dev/null; then
  sketchybar --reload
else
  brew services start sketchybar 2>/dev/null || (nohup sketchybar >/dev/null 2>&1 &)
fi
echo "  sketchybar running"

# disable dark-notify (if you use my main rice)
DN="$HOME/Library/LaunchAgents/com.user.dark-notify.plist"
if [ -f "$DN" ]; then
  launchctl unload "$DN" 2>/dev/null || true
  mv "$DN" "$DN.doom-disabled"
  pkill -f dark-notify 2>/dev/null || true
  echo "  dark-notify disabled (uninstall restores it)"
fi

# yabai
restarted=0
for plist in "$HOME"/Library/LaunchAgents/*yabai*.plist; do
  [ -f "$plist" ] || continue
  label="$(basename "$plist" .plist)"
  if launchctl kickstart -k "gui/$(id -u)/$label" 2>/dev/null; then
    echo "  yabai restarted ($label)"
    restarted=1
    break
  fi
done
[ "$restarted" = 1 ] || echo "  yabai not restarted automatically - run: yabai --restart-service"

# borders
pkill -x borders 2>/dev/null || true
if brew services restart borders >/dev/null 2>&1; then
  echo "  borders service running"
else
  nohup "$HOME/.config/borders/bordersrc" >/dev/null 2>&1 &
  echo "  borders launched"
fi

# fish
FISH="$HOME/.config/fish"
if [ -d "$FISH" ] && [ ! -L "$FISH" ]; then
  mkdir -p "$FISH/conf.d" "$FISH/functions"
  ln -sf "$REPO/fish/conf.d/zz-doom.fish" "$FISH/conf.d/zz-doom.fish"
  if [ -f "$FISH/functions/fish_prompt.fish" ] && [ ! -L "$FISH/functions/fish_prompt.fish" ]; then
    mv "$FISH/functions/fish_prompt.fish" "$FISH/functions/fish_prompt.fish.backup-$STAMP"
  fi
  ln -sf "$REPO/fish/functions/fish_prompt.fish" "$FISH/functions/fish_prompt.fish"
  if grep -q '^[^#]*starship init' "$FISH/config.fish" 2>/dev/null; then
    sed -i '' 's/^\([^#]*starship init.*\)$/# doom-rice: \1/' "$FISH/config.fish"
    echo "  fish prompt and colors linked, starship disabled"
  else
    echo "  fish prompt and colors linked"
  fi
fi

# skhd
if pgrep -x skhd >/dev/null 2>&1; then
  skhd --restart-service 2>/dev/null || pkill -x skhd || true
  echo "  skhd restarted"
fi

echo "  ghostty config symlinked, reload with cmd+shift+, (or restart ghostty)"
echo "DOOM rice installed. Rip and tear."
