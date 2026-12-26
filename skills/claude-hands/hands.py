#!/usr/bin/python3
"""Open an application, a web page or a search in one step.

  hands.py open NAME [FILE...]      open an installed app by name
  hands.py web URL                  open an address in the browser
  hands.py youtube WORDS...         open a YouTube search
  hands.py google WORDS...          open a Google search
  hands.py find NAME                list matching apps, open nothing
  hands.py pause | play             pause or resume what is playing, at once
  hands.py next | previous          change the track
  hands.py seek SECONDS             move by so many seconds, such as -10
  hands.py note add APP WORDS...    remember how the user wants things done in one app
  hands.py note remove APP [NUMBER] forget one note of the app, or all of them
  hands.py note list                show every note
Options: --browser NAME for web, youtube and google; --dry-run.
"""
import argparse
import json
import os
import pathlib
import re
import sys
from urllib.parse import quote_plus, urlsplit

from gi.repository import Gio, GLib

SEARCH = {'youtube': 'https://www.youtube.com/results?search_query=', 'google': 'https://www.google.com/search?q='}


def matches(name):
    """Installed apps for a spoken name, best first."""
    want = re.sub(r'[^\w]+', ' ', name.casefold()).split()
    if not want:
        return []
    ranked = []
    for app in Gio.DesktopAppInfo.get_all():
        if not app.should_show():
            continue
        title, ident = (app.get_name() or '').casefold(), (app.get_id() or '').casefold()
        words = re.findall(r'\w+', title)
        if ' '.join(word for word in words if not word.isdigit()) == ' '.join(want):
            rank = 0
        elif all(word in words for word in want):
            rank = 1
        elif all(word in title or word in ident for word in want):
            rank = 2
        else:
            continue
        # Of several versions of one app, the highest goes first.
        version = [int(n) for n in re.findall(r'\d+', title + ' ' + ident)]
        ranked.append((rank, [-n for n in version] or [0], len(title), ident, app))
    ranked.sort(key=lambda item: item[:4])
    best = [item for item in ranked if item[0] <= 1] or ranked
    return [item[4] for item in best]


def describe(app):
    return {'name': app.get_name(), 'id': app.get_id()}


def launch(app, uris, dry):
    # The app must not hold this command's output open, or the caller waits
    # until the app is closed.
    quiet = (GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.STDOUT_TO_DEV_NULL
             | GLib.SpawnFlags.STDERR_TO_DEV_NULL)
    if not dry and not app.launch_uris_as_manager(uris, None, quiet, None, None, None, None):
        return {'ok': False, 'error': 'the app did not start', 'app': describe(app)}
    return {'ok': True, 'dry_run': dry, 'app': describe(app), 'opened': uris}


MEDIA = {'pause': 'Pause', 'play': 'Play', 'next': 'Next', 'previous': 'Previous', 'seek': 'Seek'}


def media(command, words):
    """Control the player through MPRIS, whatever window is in front."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def call(name, path, iface, method, args=None):
        return bus.call_sync(name, path, iface, method, args, None, Gio.DBusCallFlags.NONE, 2000).unpack()

    def get(name, prop):
        return call(name, '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties', 'Get',
                    GLib.Variant('(ss)', ('org.mpris.MediaPlayer2.Player', prop)))[0]

    names = call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ListNames')[0]
    players = []
    for name in names:
        if name.startswith('org.mpris.MediaPlayer2.'):
            try:
                players.append((name, get(name, 'PlaybackStatus')))
            except GLib.Error:
                pass
    if not players:
        return {'ok': False, 'error': 'nothing that can be controlled is open'}
    playing = [name for name, status in players if status == 'Playing']
    # Pausing means silence, so it goes to every player, also to one whose
    # status is late; pausing twice does nothing. The rest act on one.
    paused = [name for name, status in players if status == 'Paused']
    targets = (playing + paused or [players[0][0]]) if command == 'pause' else (playing or paused or [players[0][0]])[:1]
    args = GLib.Variant('(x)', (int(float(words[0]) * 1_000_000),)) if command == 'seek' else None
    for name in targets:
        call(name, '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.Player', MEDIA[command], args)
    try:
        at = round(get(targets[0], 'Position') / 1_000_000, 1)
    except GLib.Error:
        at = None
    return {'ok': True, 'sent': command, 'status_before': dict(players)[targets[0]], 'title': get(targets[0], 'Metadata').get('xesam:title'), 'at_seconds': at}


def notes_file():
    base = os.environ.get('XDG_CONFIG_HOME') or pathlib.Path.home()/'.config'
    return pathlib.Path(base)/'claude-hands'/'notes.json'


def read_notes():
    try:
        return json.loads(notes_file().read_text())
    except FileNotFoundError:
        return {}


def note_key(app):
    # What its windows are called, without a version number at the end.
    name = app.get_startup_wm_class() or (app.get_id() or '').removesuffix('.desktop')
    return re.sub(r'[-_ ]v?\d[\d.]*$', '', name)


def note(words):
    notes = read_notes()
    action = words[0]
    if action == 'list':
        return {'ok': True, 'notes': notes}
    found = matches(words[1]) if len(words) > 1 else []
    if not found:
        return {'ok': False, 'error': 'no installed app matches ' + repr(' '.join(words[1:2]))}
    key = note_key(found[0])
    lines = notes.get(key, [])
    if action == 'add':
        text = ' '.join(words[2:]).strip()
        if not text or len(text) > 500 or len(lines) >= 20:
            return {'ok': False, 'error': 'a note has 1 to 500 letters, and an app at most 20 notes'}
        if text not in lines:
            lines.append(text)
    elif action == 'remove':
        if len(words) == 2:
            lines = []
        elif words[2].isdigit() and 1 <= int(words[2]) <= len(lines):
            del lines[int(words[2]) - 1]
        else:
            return {'ok': False, 'error': f'{key} has {len(lines)} notes'}
    else:
        return {'ok': False, 'error': 'use note add, note remove or note list'}
    notes.pop(key, None)
    if lines:
        notes[key] = lines
    path = notes_file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fresh = path.with_name(f'.notes.{os.getpid()}')
    fresh.touch(mode=0o600)
    fresh.write_text(json.dumps(notes, ensure_ascii=False, indent=2))
    fresh.replace(path)
    return {'ok': True, 'app': key, 'notes': lines}


def run(args):
    if args.command == 'note':
        return note(args.words)
    if args.command in MEDIA:
        return media(args.command, args.words)
    if args.command == 'find':
        return {'ok': True, 'apps': [describe(app) for app in matches(' '.join(args.words))]}
    if args.command == 'open':
        found = matches(args.words[0])
        if not found:
            return {'ok': False, 'error': f'no installed app matches {args.words[0]!r}'}
        result = launch(found[0], [Gio.File.new_for_commandline_arg(f).get_uri() for f in args.words[1:]], args.dry_run)
        lines = read_notes().get(note_key(found[0]))
        return {**result, 'user_notes': lines} if lines else result
    if args.command == 'web':
        url = args.words[0] if '://' in args.words[0] else 'https://' + args.words[0]
        if urlsplit(url).scheme not in ('http', 'https'):
            return {'ok': False, 'error': 'only http and https addresses are opened'}
    else:
        url = SEARCH[args.command] + quote_plus(' '.join(args.words))
    if args.browser:
        found = matches(args.browser)
        app = found[0] if found else None
    else:
        app = Gio.AppInfo.get_default_for_uri_scheme('https')
    if app is None:
        return {'ok': False, 'error': 'no such browser is installed'}
    return launch(app, [url], args.dry_run)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('open', 'web', 'youtube', 'google', 'find', 'note', *MEDIA))
    parser.add_argument('words', nargs='*')
    parser.add_argument('--browser')
    parser.add_argument('--dry-run', action='store_true')
    # A seek such as -10 is a number, not an option.
    args, extra = parser.parse_known_args()
    if args.command == 'seek' and len(args.words + extra) == 1:
        args.words, extra = args.words + extra, []
        try:
            float(args.words[0])
        except ValueError:
            parser.error('seek needs a number of seconds')
    if extra or bool(args.words) != (args.command not in MEDIA or args.command == 'seek'):
        parser.error('wrong arguments for ' + args.command)
    result = run(args)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
