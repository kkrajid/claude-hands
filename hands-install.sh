#!/bin/sh
# Install or remove the Claude hands build for this user.
#   ./hands-install.sh            install
#   ./hands-install.sh --remove   go back to the released version
# The released plugin stays as it is: COMPUTER_USE_LINUX_BIN, which its
# launcher reads, points Claude Code to this build.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
dest="$HOME/.local/share/claude-hands"
uuid=computer-use-linux@avifenesh.dev
ext="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$uuid"
skill="$HOME/.claude/skills/claude-hands"
settings="$HOME/.claude/settings.json"

set_env() {
  python3 -I - "$settings" "$1" <<'PY'
import json, os, pathlib, sys, tempfile
path, value = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2]
data = json.loads(path.read_text()) if path.exists() else {}
env = data.setdefault('env', {})
ours = {
    'COMPUTER_USE_LINUX_BIN': value,
    # GNOME asks once per kind of input and then remembers the answer.
    'COMPUTER_USE_LINUX_PERSIST_REMOTE_DESKTOP': '1',
}
for key in ours:
    env.pop(key, None)
if value:
    env.update(ours)
if not env:
    del data['env']
path.parent.mkdir(parents=True, exist_ok=True)
fd, tmp = tempfile.mkstemp(dir=path.parent)
with os.fdopen(fd, 'w') as f:
    f.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
if path.exists():
    os.chmod(tmp, path.stat().st_mode & 0o777)
os.replace(tmp, path)
PY
}

if [ "${1:-}" = --remove ]; then
  set_env ''
  # Drop the remembered GNOME grants, so nothing can reuse them.
  rm -f "${XDG_STATE_HOME:-$HOME/.local/state}/computer-use-linux/"remote-desktop-*.token
  if [ -d "$dest/extension-backup" ] && [ -d "$ext" ]; then
    cp "$dest/extension-backup/"* "$ext/"
  fi
  [ ! -x "$skill/mic.sh" ] || [ ! -f "${XDG_CONFIG_HOME:-$HOME/.config}/claude-hands/plain-microphone" ] || "$skill/mic.sh" off
  rm -f "$skill/SKILL.md" "$skill/hands.py" "$skill/mic.sh" "$skill/echo-cancel.conf"
  rmdir "$skill" 2>/dev/null || true
  rm -f "$dest/bin/computer-use-linux" "$dest/bin/computer-use-linux-indicator" "$dest/bin/computer-use-linux-cosmic"
  echo "Removed. Restart Claude; on GNOME, log out and back in first."
  exit 0
fi

stop() { echo "$1" >&2; exit 1; }
[ "$(uname -s)" = Linux ] || stop "This build runs only on Linux."
# A shared package carries the programs in bin/<machine>, a source checkout
# builds them.
machine=$(uname -m)
bins="$here/bin/$machine"
if [ ! -d "$here/bin" ]; then
  bins="$here/target/release"
elif [ ! -d "$bins" ]; then
  stop "There is no ready-made build for $machine. Build it yourself: rm -r bin && cargo build --release --bins --locked"
fi
for name in computer-use-linux computer-use-linux-indicator computer-use-linux-cosmic; do
  [ -x "$bins/$name" ] || stop "Missing $bins/$name. In a source checkout, build first: cargo build --release --bins --locked"
done
"$bins/computer-use-linux" --help >/dev/null 2>&1 || stop "The program does not start on this system."

# Installs nothing itself: that needs the administrator password.
install_hint() {
  if command -v apt-get >/dev/null; then echo "sudo apt install $1"
  elif command -v dnf >/dev/null; then echo "sudo dnf install $2"
  elif command -v pacman >/dev/null; then echo "sudo pacman -S $3"
  elif command -v zypper >/dev/null; then echo "sudo zypper install $4"
  elif command -v apk >/dev/null; then echo "sudo apk add $5"
  else echo "install these with your package manager: $1"; fi
}
command -v python3 >/dev/null && python3 -c 'from gi.repository import Gio' 2>/dev/null ||
  stop "Install Python with GObject first: $(install_hint 'python3 python3-gi' 'python3 python3-gobject' 'python python-gobject' 'python3 python3-gobject' 'python3 py3-gobject3')"
[ -d "$HOME/.claude/plugins/marketplaces/computer-use-linux" ] || stop "Add the plugin first:
  claude plugin marketplace add agent-sh/computer-use-linux
  claude plugin install computer-use-linux@computer-use-linux"

# What the mouse and keyboard need, by desktop.
gnome=
command -v gnome-shell >/dev/null && gnome=1
desktop=$(printf %s "${XDG_CURRENT_DESKTOP:-}" | tr 'A-Z' 'a-z')
need=
if [ "${XDG_SESSION_TYPE:-}" = x11 ]; then
  for tool in xdotool wmctrl xprop; do command -v $tool >/dev/null || need=1; done
  [ -z "$need" ] || need=$(install_hint 'xdotool wmctrl x11-utils' 'xdotool wmctrl xprop' 'xdotool wmctrl xorg-xprop' 'xdotool wmctrl xprop' 'xdotool wmctrl xprop')
else
  case ":$desktop:" in
    *:gnome:*|*:kde:*|*:cosmic:*|::) ;;
    *) for tool in wtype grim; do command -v $tool >/dev/null || need=1; done
       [ -z "$need" ] || need=$(install_hint 'wtype grim' 'wtype grim' 'wtype grim' 'wtype grim' 'wtype grim') ;;
  esac
fi
[ -z "$need" ] || stop "This desktop needs a few small programs for the mouse, keyboard and screenshots. Run this, then run the installer again:
  $need"

mkdir -p "$dest/bin" "$skill"
[ -z "$gnome" ] || mkdir -p "$ext"
if [ -f "$ext/extension.js" ] && [ ! -d "$dest/extension-backup" ]; then
  mkdir "$dest/extension-backup"
  cp "$ext/extension.js" "$ext/metadata.json" "$dest/extension-backup/"
fi
for name in computer-use-linux computer-use-linux-indicator computer-use-linux-cosmic; do
  install -m 755 "$bins/$name" "$dest/bin/$name"
done
[ -z "$gnome" ] || cp "$here/gnome-shell-extension/$uuid/extension.js" "$here/gnome-shell-extension/$uuid/metadata.json" "$ext/"
cp "$here/skills/claude-hands/SKILL.md" "$here/skills/claude-hands/hands.py" "$here/skills/claude-hands/mic.sh" "$here/skills/claude-hands/echo-cancel.conf" "$skill/"
if [ -f "$settings" ] && [ ! -f "$dest/settings.json.backup" ]; then
  (umask 077; cp "$settings" "$dest/settings.json.backup")
fi
if [ -n "$gnome" ]; then
  # Turns the extension on for the next login.
  "$dest/bin/computer-use-linux" setup-window-targeting >/dev/null || echo "Could not turn the GNOME extension on; turn on Computer Use Linux in the Extensions app after logging in." >&2
fi
"$dest/bin/computer-use-linux" setup >/dev/null || echo "Could not turn accessibility on; ask Claude to run setup_accessibility." >&2
set_env "$dest/bin/computer-use-linux"
if [ -n "$gnome" ]; then
  echo "Installed. Log out and back in once, then restart Claude."
else
  echo "Installed. Restart Claude."
fi
