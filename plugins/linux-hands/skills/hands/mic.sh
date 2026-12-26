#!/bin/sh
# Keep what this computer plays out of its microphone.
#   mic.sh on      use the filtered microphone, also after the next login
#   mic.sh off     go back to the plain microphone
#   mic.sh status
set -eu
here=$(cd "$(dirname "$0")" && pwd)
unit=claude-hands-mic.service
conf="${XDG_CONFIG_HOME:-$HOME/.config}"
name=claude_hands_mic
default_name() { wpctl inspect @DEFAULT_AUDIO_SOURCE@ 2>/dev/null | sed -n 's/.*node.name = "\(.*\)"/\1/p'; }
id_of() { pw-cli ls Node | awk -v n="\"$1\"" '/^\tid /{sub(",","",$2); id=$2} $1=="node.name" && $3==n {print id; exit}'; }
muted() { wpctl get-volume "$1" | grep -q MUTED; }

case "${1:-}" in
on)
  before=$(default_name)
  if [ "$before" = "$name" ]; then echo "already on"; exit 0; fi
  raw=$(id_of "$before")
  mkdir -p "$conf/claude-hands" "$conf/systemd/user"
  cp "$here/echo-cancel.conf" "$conf/claude-hands/echo-cancel.conf"
  echo "$before" > "$conf/claude-hands/plain-microphone"
  # Always listen to this microphone, not to whatever is the default.
  sed -i "s|node.passive = true|node.passive = true target.object = \"$before\"|" "$conf/claude-hands/echo-cancel.conf"
  cat > "$conf/systemd/user/$unit" <<UNIT
[Unit]
Description=Microphone without the sound this computer plays
After=pipewire.service wireplumber.service
BindsTo=pipewire.service

[Service]
ExecStart=/usr/bin/pipewire -c $conf/claude-hands/echo-cancel.conf
Restart=on-failure

[Install]
WantedBy=pipewire.service
UNIT
  systemctl --user daemon-reload
  systemctl --user enable --quiet --now "$unit"
  new=; for _ in 1 2 3 4 5 6 7 8 9 10; do new=$(id_of $name); [ -n "$new" ] && break; sleep .3; done
  if [ -z "$new" ]; then
    systemctl --user disable --quiet --now "$unit"; echo "the filter did not start; nothing changed" >&2; exit 1
  fi
  # A muted microphone stays muted: the mute moves to the filtered one,
  # which the mute key now controls.
  if muted "$raw"; then
    wpctl set-mute "$new" 1; wpctl set-default "$new"; sleep .5; wpctl set-mute "$raw" 0
  else
    wpctl set-mute "$new" 0; wpctl set-default "$new"
  fi
  echo "on, instead of $before" ;;
off)
  raw=$(id_of "$(cat "$conf/claude-hands/plain-microphone")"); new=$(id_of $name)
  if [ -n "$new" ] && muted "$new"; then wpctl set-mute "$raw" 1; fi
  wpctl set-default "$raw"
  systemctl --user disable --quiet --now "$unit"
  rm -f "$conf/systemd/user/$unit" "$conf/claude-hands/echo-cancel.conf" "$conf/claude-hands/plain-microphone"
  systemctl --user daemon-reload
  echo off ;;
status) default_name; wpctl get-volume @DEFAULT_AUDIO_SOURCE@; systemctl --user is-active "$unit" || true ;;
*) sed -n '2,5p' "$0" >&2; exit 2 ;;
esac
