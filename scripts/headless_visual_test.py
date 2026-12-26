#!/usr/bin/env python3
"""Watch the on-screen cursor in a private, invisible GNOME session.

Usage: headless_visual_test.py SERVER_BINARY OUTPUT_DIR
Runs its own bus, home, runtime directory and headless Shell; the user's
desktop, settings and extensions are not touched.
"""
import json, os, pathlib, select, shutil, subprocess, sys, time

from socket_fixture import INDICATOR_SOCKET, private_bus_config, socket_tempdir

REPO = pathlib.Path(__file__).resolve().parent.parent
UUID = 'computer-use-linux@avifenesh.dev'


def outer(server, out):
    out.mkdir(parents=True, exist_ok=True)
    with socket_tempdir('cul-', [f'run/{INDICATOR_SOCKET}'], bus_dir='run') as root:
        root = pathlib.Path(root)
        env = {k: os.environ[k] for k in ('PATH', 'LANG', 'USER', 'LOGNAME') if k in os.environ}
        env.update(HOME=str(root), XDG_CONFIG_HOME=str(root/'config'), XDG_DATA_HOME=str(root/'data'),
                   XDG_CACHE_HOME=str(root/'cache'), XDG_STATE_HOME=str(root/'state'), XDG_RUNTIME_DIR=str(root/'run'),
                   XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_DESKTOP='gnome', XDG_SESSION_TYPE='wayland',
                   GSETTINGS_BACKEND='keyfile', LIBGL_ALWAYS_SOFTWARE='1', CU_DISABLE_ABS_POINTER='1',
                   COMPUTER_USE_LINUX_AGENT_NAME='Claude')
        for name in ('config', 'data', 'cache', 'state', 'run'):
            (root/name).mkdir(mode=0o700)
        shutil.copytree(REPO/'gnome-shell-extension'/UUID, root/'data/gnome-shell/extensions'/UUID)
        config = private_bus_config(root/'bus.conf', root/'run', ('org.a11y.Bus',))
        try:
            return subprocess.run(['dbus-run-session', f'--config-file={config}', '--', sys.executable, __file__, '--inner', str(server), str(out)],
                                  env=env, timeout=110).returncode
        finally:
            # The overlay outlives its server by design; this one is ours.
            home = f'HOME={root}'.encode()
            for proc in pathlib.Path('/proc').glob('[0-9]*'):
                try:
                    if home in (proc/'environ').read_bytes().split(b'\0'):
                        os.kill(int(proc.name), 15)
                except (OSError, ValueError):
                    pass


class Rpc:
    def __init__(self, server, log):
        self.p = subprocess.Popen([server, 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, bufsize=1)
        self.n = 0
        self.call('initialize', dict(protocolVersion='2025-06-18', capabilities={}, clientInfo=dict(name='claude-code', version='1')))
        self.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')

    def send(self, method, params):
        self.n += 1
        self.p.stdin.write(json.dumps(dict(jsonrpc='2.0', id=self.n, method=method, params=params))+'\n')
        return self.n

    def wait(self, ident, limit=20):
        end = time.monotonic()+limit
        while time.monotonic() < end:
            if select.select([self.p.stdout], [], [], .1)[0]:
                msg = json.loads(self.p.stdout.readline())
                if msg.get('id') == ident:
                    return msg.get('result', msg)
        raise TimeoutError(ident)

    def call(self, method, params):
        return self.wait(self.send(method, params))

    def tool(self, name, **args):
        result = self.call('tools/call', dict(name=name, arguments=args))
        return next(json.loads(c['text']) for c in result['content'] if c['type'] == 'text')


def shot(path):
    path.unlink(missing_ok=True)
    subprocess.run(['gdbus', 'call', '--session', '-d', 'org.gnome.Shell.Screenshot', '-o', '/org/gnome/Shell/Screenshot',
                    '-m', 'org.gnome.Shell.Screenshot.Screenshot', 'false', 'false', str(path)], check=True, stdout=subprocess.DEVNULL, timeout=10)


def inner(server, out):
    procs = []
    log = open(out/'session.log', 'w')
    def start(*cmd, **kw):
        procs.append(subprocess.Popen(cmd, stdout=kw.pop('stdout', log), stderr=log, **kw)); return procs[-1]
    try:
        for schema, key, value in (('org.gnome.shell', 'enabled-extensions', f"['{UUID}']"),
                                   ('org.gnome.shell', 'welcome-dialog-last-shown-version', "'999'"),
                                   ('org.gnome.desktop.interface', 'toolkit-accessibility', 'true')):
            subprocess.run(['gsettings', 'set', schema, key, value], check=True)
        start('gnome-shell', '--headless', '--unsafe-mode', '--no-x11', '--virtual-monitor', '1280x800', '--wayland-display', 'wayland-cul')
        sock = pathlib.Path(os.environ['XDG_RUNTIME_DIR'])/'wayland-cul'
        end = time.monotonic()+20
        while not sock.exists():
            if time.monotonic() > end: raise TimeoutError('gnome-shell did not start')
            time.sleep(.2)
        os.environ['WAYLAND_DISPLAY'] = 'wayland-cul'
        start('dbus-monitor', '--session', "interface='dev.avifenesh.ComputerUseLinux.WindowControl',member='ShowIndicator'", stdout=open(out/'events.log', 'w'))
        time.sleep(2)
        # A headless Shell has no input devices, and Firefox takes no edits in a
        # window without keyboard focus. This session exists only here.
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        def mutter(path, iface, method, args=None):
            return bus.call_sync('org.gnome.Mutter.RemoteDesktop', path, 'org.gnome.Mutter.RemoteDesktop'+iface, method, args, None, 0, 5000, None)
        seat, = mutter('/org/gnome/Mutter/RemoteDesktop', '', 'CreateSession').unpack()
        mutter(seat, '.Session', 'Start')
        for down in (True, False):
            mutter(seat, '.Session', 'NotifyKeyboardKeycode', GLib.Variant('(ub)', (42, down)))
        mutter(seat, '.Session', 'NotifyPointerMotionRelative', GLib.Variant('(dd)', (1, 1)))
        rpc = Rpc(server, log); procs.append(rpc.p)
        failed = []
        def check(name, ok, detail=''):
            print('PASS' if ok else 'FAIL', name, detail)
            if not ok: failed.append(name)
        def state(app, **kw):
            rpc.call('tools/call', dict(name='activate_window', arguments=dict(app_id=app)))
            time.sleep(.6)
            return rpc.tool('get_app_state', app_id=app, include_screenshot=False, tree_detail='compact', **kw)
        def find(st, role, name=''):
            return next((n for n in st['accessibility_tree'] if role in n['role'] and name in (n.get('name') or '')), None)
        def act(tool, picture=None, **args):
            ident = rpc.send('tools/call', dict(name=tool, arguments=args))
            result = json.loads(rpc.wait(ident)['content'][0]['text'])
            if picture: shot(out/picture)
            return result

        began = time.monotonic()
        opened = subprocess.run(['/usr/bin/python3', str(REPO/'plugins/linux-hands/skills/hands/hands.py'), 'open', 'calculator'], capture_output=True, text=True, timeout=15)
        while 'alculator' not in json.dumps(rpc.tool('list_windows')) and time.monotonic()-began < 10: time.sleep(.1)
        check('hands open calculator', 'alculator' in json.dumps(rpc.tool('list_windows')), f'{time.monotonic()-began:.2f}s to a window ' + opened.stdout.strip()[:120])
        time.sleep(1)
        st = state('org.gnome.Calculator')
        for i in [find(st, 'button', key)['index'] for key in '7×6=']:
            began = time.monotonic(); act('click', element_index=i); print('page click took', round(time.monotonic()-began, 3))
        time.sleep(.4)
        field = find(state('org.gnome.Calculator'), 'text box')
        check('calculator 7x6', '42' in json.dumps(field), json.dumps(field))

        # The user takes the mouse back. The virtual seat stands in for it.
        import threading
        seven = find(state('org.gnome.Calculator'), 'button', '7')['index']
        nudge = lambda dx: mutter(seat, '.Session', 'NotifyPointerMotionRelative', GLib.Variant('(dd)', (dx, 0)))
        def batch(steps, at=None, by=80, **kw):
            timer = at is not None and threading.Timer(at, nudge, [by])
            if timer: timer.start()
            began = time.monotonic()
            blocks = [c['text'] for c in rpc.call('tools/call', dict(name='run_batch', arguments=dict(steps=steps, **kw)))['content'] if c['type'] == 'text']
            if timer: timer.join()
            return blocks, json.loads(blocks[-1]), time.monotonic()-began
        click = dict(tool='click', args=dict(element_index=seven))
        blocks, done, _ = batch([click]*4, delay_ms=200)
        check('mouse still: batch finishes', done['ok'] and done['completed_steps'] == 4, done['completed_steps'])
        blocks, done, _ = batch([click]*4, at=.7, by=10, delay_ms=200)
        check('mouse bumped 10px: batch finishes', done['ok'], done['completed_steps'])
        blocks, done, took = batch([click]*20, at=1, delay_ms=200, stop_on_error=False)
        check('mouse moved: batch stops', blocks[0].startswith('Stopped: the user moved') and done['completed_steps'] < 10, f"{done['completed_steps']} of 20 steps, {took:.2f}s")
        blocks, done, took = batch([dict(sleep_ms=8000), click], at=1)
        check('mouse moved: a wait ends at once', not done['ok'] and took < 1.5, f'{took:.2f}s after a move at 1s')
        nudge(-160)
        blocks, done, _ = batch([click]*2)
        check('next call works again', done['ok'], done['completed_steps'])

        def watch(steps=(), **kw):
            got = rpc.call('tools/call', dict(name='run_batch', arguments=dict(steps=[*steps, dict(tool='watch_screen', args=kw)])))['content']
            step = json.loads(got[-1]['text'])['results'][-1]
            return step.get('result') or step, sum(c['type'] == 'image' for c in got)
        seen, pictures = watch()
        check('still screen: nothing changed', seen['stopped_because'] == 'nothing_changed' and pictures == 1, seen)
        print('page watch rate', round(seen['frames_seen']*1000/seen['elapsed_ms'], 1), 'per second')
        seen, pictures = watch([click])
        check('watching works right after a click', seen['ok'] and pictures >= 1, seen['stopped_because'])
        blink = pathlib.Path(os.environ['HOME'])/'blink.py'
        blink.write_text('''import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib
css = Gtk.CssProvider()
def up(app):
    w = Gtk.ApplicationWindow(application=app, title='Blink', default_width=400, default_height=300)
    Gtk.StyleContext.add_provider_for_display(w.get_display(), css, 800)
    w.present(); left = [6]
    def turn():
        left[0] -= 1
        css.load_from_string('window { background: %s; }' % ('#c00' if left[0] % 2 else '#0a0'))
        return left[0] > 0
    GLib.timeout_add(900, lambda: GLib.timeout_add(500, turn) and False)
app = Gtk.Application(application_id='test.Blink'); app.connect('activate', up); app.run()
''')
        start('/usr/bin/python3', str(blink))
        seen, pictures = watch(settle_ms=1100, duration_ms=9000)
        check('moving window is followed to its end', seen['stopped_because'] == 'settled' and seen['change_count'] >= 6 and pictures == 2, seen)
        procs[-1].terminate(); time.sleep(.5)

        note = pathlib.Path(os.environ['HOME'])/'note.txt'; note.write_text('')
        start('gnome-text-editor', '--standalone', str(note)); time.sleep(4)
        st = state('org.gnome.TextEditor')
        fields = [n for n in st['accessibility_tree'] if 'text' in n['role'] and 'editable' in n.get('states', [])]
        text = 'നമസ്കാരം Claude 123'
        if fields:
            res = act('type_text', 'typing.png', element_index=fields[0]['index'], text=text, delivery='background')
            check('editor Malayalam', res['ok'], res['message'][:160])
        else:
            check('editor field found', False, [n['role'] for n in st['accessibility_tree']][:40])

        for n in (1, 2, 3):
            (note.parent/f'p{n}.html').write_text(f'<title>Page {n}</title><h1>Page {n}</h1><input aria-label="Box {n}" oninput="document.title=\'Got \'+this.value"><button onclick="document.title=\'Pressed {n}\'">Press {n}</button>')
        os.environ['MOZ_ENABLE_WAYLAND'] = '1'
        prof = note.parent/'prof'; prof.mkdir()
        (prof/'user.js').write_text('user_pref("browser.aboutwelcome.enabled",false);user_pref("datareporting.policy.dataSubmissionEnabled",false);user_pref("browser.shell.checkDefaultBrowser",false);user_pref("accessibility.force_disabled",-1);user_pref("app.normandy.enabled",false);')
        start('firefox-esr', '--no-remote', '--profile', str(prof), *(f'file://{note.parent}/p{n}.html' for n in (1, 2, 3)))
        time.sleep(9)
        app = next((w['app_id'] or w['wm_class'] for w in rpc.tool('list_windows')['windows'] if 'irefox' in json.dumps(w)), 'firefox-esr')
        for n in (2, 3, 1):
            tab = find(state(app), 'page tab', f'Page {n}')
            if not tab: check(f'firefox tab {n} found', False); continue
            res = act('click', f'tab{n}.png', element_index=tab['index'])
            time.sleep(.6)
            title = next(w['title'] for w in rpc.tool('list_windows')['windows'] if 'irefox' in json.dumps(w))
            check(f'firefox tab {n}', f'Page {n}' in title, title + ' | ' + res['message'][:120])
        st = state(app)
        box, button = find(st, 'entry', 'Box 1') or find(st, 'text', 'Box 1'), find(st, 'button', 'Press 1')
        # Firefox answers AT-SPI edits of a web field with success and drops
        # them. The tool has to report that, not claim the text went in.
        res = act('type_text', element_index=box['index'], text=text, delivery='background')
        check('firefox dropped edit is reported', not res['ok'], res['message'][:100])
        if button:
            act('click', element_index=button['index']); time.sleep(.5)
            titles = [w['title'] for w in rpc.tool('list_windows')['windows']]
            check('firefox button', any('Pressed 1' in t for t in titles), titles)
        print('failed:', failed)
        if failed: raise SystemExit(1)
    finally:
        for p in reversed(procs):
            p.terminate()
        for p in procs:
            try: p.wait(5)
            except subprocess.TimeoutExpired: p.kill()


if __name__ != '__main__':
    pass
elif sys.argv[1] == '--inner':
    inner(sys.argv[2], pathlib.Path(sys.argv[3]))
else:
    sys.exit(outer(pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()))
