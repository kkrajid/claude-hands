#!/usr/bin/python3
"""Open an application, a web page or a search in one step.

  hands.py open NAME [FILE...]      open an installed app by name
  hands.py web URL                  open an address in the browser
  hands.py youtube WORDS...         open a YouTube search
  hands.py google WORDS...          open a Google search
  hands.py find NAME                list matching apps, open nothing
Options: --browser NAME for web, youtube and google; --dry-run.
"""
import argparse
import json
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


def run(args):
    if args.command == 'find':
        return {'ok': True, 'apps': [describe(app) for app in matches(' '.join(args.words))]}
    if args.command == 'open':
        found = matches(args.words[0])
        if not found:
            return {'ok': False, 'error': f'no installed app matches {args.words[0]!r}'}
        return launch(found[0], [Gio.File.new_for_commandline_arg(f).get_uri() for f in args.words[1:]], args.dry_run)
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
    parser.add_argument('command', choices=('open', 'web', 'youtube', 'google', 'find'))
    parser.add_argument('words', nargs='+')
    parser.add_argument('--browser')
    parser.add_argument('--dry-run', action='store_true')
    result = run(parser.parse_args())
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
