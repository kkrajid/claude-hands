#!/bin/sh
# Removes what the old hands-install.sh put on this computer. The plugin does
# not need that any more. Run it before installing the plugin.
set -eu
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
