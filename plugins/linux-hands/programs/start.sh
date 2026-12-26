#!/bin/sh
# Starts the program made for this computer. Messages go to stderr: stdout
# belongs to the conversation with Claude Code.
here=$(cd "$(dirname "$0")" && pwd)
program="$here/$(uname -m)/computer-use-linux"
if [ "$(uname -s)" != Linux ] || [ ! -x "$program" ]; then
  echo "Claude hands has no program for $(uname -s) on $(uname -m); it works on Linux with x86_64 or aarch64." >&2
  exit 64
fi
# GNOME and KDE ask once per kind of input and then remember the answer.
: "${COMPUTER_USE_LINUX_PERSIST_REMOTE_DESKTOP=1}"
export COMPUTER_USE_LINUX_PERSIST_REMOTE_DESKTOP
exec "$program" "$@"
