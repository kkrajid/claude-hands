#!/bin/sh
# Says which small programs this desktop still needs. Installs nothing: that
# needs the administrator password.
install_hint() {
  if command -v apt-get >/dev/null; then echo "sudo apt install $1"
  elif command -v dnf >/dev/null; then echo "sudo dnf install $2"
  elif command -v pacman >/dev/null; then echo "sudo pacman -S $3"
  elif command -v zypper >/dev/null; then echo "sudo zypper install $4"
  elif command -v apk >/dev/null; then echo "sudo apk add $5"
  else echo "install these with your package manager: $1"; fi
}
missing=
command -v python3 >/dev/null && python3 -c 'from gi.repository import Gio' 2>/dev/null || {
  missing=1
  install_hint 'python3 python3-gi' 'python3 python3-gobject' 'python python-gobject' 'python3 python3-gobject' 'python3 py3-gobject3'
}
need=
if [ "${XDG_SESSION_TYPE:-}" = x11 ]; then
  for tool in xdotool wmctrl xprop; do command -v $tool >/dev/null || need=1; done
  [ -z "$need" ] || install_hint 'xdotool wmctrl x11-utils' 'xdotool wmctrl xprop' 'xdotool wmctrl xorg-xprop' 'xdotool wmctrl xprop' 'xdotool wmctrl xprop'
else
  case ":$(printf %s "${XDG_CURRENT_DESKTOP:-}" | tr 'A-Z' 'a-z'):" in
    *:gnome:*|*:kde:*|*:cosmic:*|::) ;;
    *) for tool in wtype grim; do command -v $tool >/dev/null || need=1; done
       [ -z "$need" ] || install_hint 'wtype grim' 'wtype grim' 'wtype grim' 'wtype grim' 'wtype grim' ;;
  esac
fi
[ -n "$missing$need" ] || echo "Nothing is missing."
