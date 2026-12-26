#!/usr/bin/env python3
"""Click, type, scroll, drag and stop on one desktop, checked by the window
that receives the input.

Usage: any_desktop_test.py SERVER_BINARY DESKTOP
DESKTOP: openbox, xfce, sway, labwc or kde. Meant for a container: it starts the
desktop itself, without a screen, and touches no other session. For kde it also
needs plasma-workspace, xdg-desktop-portal-kde, qt6-wayland and /dev/dri.
"""
import base64, json, os, pathlib, select, shutil, subprocess, sys, tempfile, threading, time

APP = r'''
import gi, json, sys
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
if len(sys.argv) > 2:
    GLib.set_prgname(sys.argv[2]); Gdk.set_program_class(sys.argv[2])
    css = Gtk.CssProvider(); css.load_from_data(b"* { background: #c00000; }")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 800)
log = open(sys.argv[1], "a", buffering=1)
say = lambda **k: log.write(json.dumps(k) + "\n")
win = Gtk.Window(title="hands-test")
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
entry = Gtk.Entry(); entry.connect("changed", lambda e: say(text=e.get_text()))
entry.connect("activate", lambda e: say(enter=True))
area = Gtk.EventBox(); area.set_size_request(400, 300)
area.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
area.connect("button-press-event", lambda w, e: say(press=e.button, x=e.x, y=e.y))
area.connect("button-release-event", lambda w, e: say(release=e.button, x=e.x, y=e.y))
def scroll(w, e):
    ok, dx, dy = e.get_scroll_deltas()
    say(scroll="up" if e.direction == Gdk.ScrollDirection.UP or (ok and dy < 0) else "down" if e.direction == Gdk.ScrollDirection.DOWN or (ok and dy > 0) else "none")
area.connect("scroll-event", scroll)
box.pack_start(entry, False, False, 0); box.pack_start(area, True, True, 0)
win.add(box); win.connect("destroy", Gtk.main_quit); win.maximize(); win.show_all()
say(ready=True)
Gtk.main()
'''


class Rpc:
    def __init__(self, server):
        self.p = subprocess.Popen([server, 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=open('/tmp/server.log', 'w'), text=True, bufsize=1)
        self.n = 0
        self.call('initialize', dict(protocolVersion='2025-06-18', capabilities={}, clientInfo=dict(name='claude-code', version='1')))
        self.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')

    def call(self, method, params):
        self.n += 1
        self.p.stdin.write(json.dumps(dict(jsonrpc='2.0', id=self.n, method=method, params=params)) + '\n')
        end = time.time() + 30
        while time.time() < end:
            if select.select([self.p.stdout], [], [], 1)[0]:
                line = self.p.stdout.readline()
                if not line:
                    raise RuntimeError('server ended')
                reply = json.loads(line)
                if reply.get('id') == self.n:
                    return reply.get('result') or reply
        raise TimeoutError(method)

    def tool(self, name, **args):
        start = time.time()
        result = self.call('tools/call', dict(name=name, arguments=args))
        text = ' '.join(b.get('text', '') for b in result.get('content', []))
        return text, round((time.time() - start) * 1000), any(b['type'] == 'image' for b in result.get('content', []))


def start(name, tmp):
    env = os.environ
    env.update(XDG_CURRENT_DESKTOP=dict(xfce='XFCE', kde='KDE').get(name, name), LIBGL_ALWAYS_SOFTWARE='1', NO_AT_BRIDGE='0')
    if name in ('openbox', 'xfce'):
        env.update(DISPLAY=':77', XDG_SESSION_TYPE='x11')
        env.pop('WAYLAND_DISPLAY', None)
        subprocess.Popen(['Xvfb', ':77', '-screen', '0', '1280x800x24'], stderr=subprocess.DEVNULL)
        time.sleep(1.5)
        subprocess.Popen(['openbox' if name == 'openbox' else 'xfwm4'], stderr=subprocess.DEVNULL)
    else:
        env.update(XDG_SESSION_TYPE='wayland', WLR_BACKENDS='headless', WLR_LIBINPUT_NO_DEVICES='1', WLR_RENDERER='pixman')
        env.pop('DISPLAY', None)
        if name == 'kde':
            # Where KDE's own screenshot service saves its pictures.
            pathlib.Path.home().joinpath('Pictures').mkdir(parents=True, exist_ok=True)
            env.update(KWIN_WAYLAND_NO_PERMISSION_CHECKS='1', KWIN_SCREENSHOT_NO_PERMISSION_CHECKS='1', KWIN_COMPOSE='O2', XDG_MENU_PREFIX='plasma-')
            env.pop('LIBGL_ALWAYS_SOFTWARE', None)
            subprocess.Popen([shutil.copy('/usr/bin/kwin_wayland', tmp), '--virtual', '--width', '1280', '--height', '800', '--socket', 'wayland-1', '--no-lockscreen'], stderr=open('/tmp/kwin.log', 'w'))
        else:
            conf = tmp / 'config'
            conf.write_text('output HEADLESS-1 resolution 1280x720\n' if name == 'sway' else '')
            subprocess.Popen(['sway', '-c', str(conf)] if name == 'sway' else ['labwc'], stderr=open('/tmp/wm.log', 'w'))
        run = pathlib.Path(env['XDG_RUNTIME_DIR'])
        for _ in range(100):
            sockets = [p.name for p in run.glob('wayland-*') if not p.name.endswith('.lock')]
            if sockets:
                break
            time.sleep(.1)
        env['WAYLAND_DISPLAY'] = sockets[0]
        env['GDK_BACKEND'] = 'wayland'
        for p in run.glob('sway-ipc.*'):
            env['SWAYSOCK'] = str(p)
        if name in ('sway', 'labwc'):
            # Stands in for the keyboard a real computer has.
            subprocess.Popen(['wtype', '-s', '600000', '-k', 'Shift_L'])
        if name == 'kde':
            # The part that asks "Allow remote control?". Nobody is here to
            # answer, so its own permission store is told yes, in this
            # container only.
            env.update(QT_QPA_PLATFORM='wayland', KDE_FULL_SESSION='true', KDE_SESSION_VERSION='6', XDG_CONFIG_HOME=str(tmp / 'conf'))
            (tmp / 'conf/xdg-desktop-portal').mkdir(parents=True)
            (tmp / 'conf/xdg-desktop-portal/portals.conf').write_text('[preferred]\ndefault=kde\n')
            subprocess.run(['dbus-update-activation-environment', '--all'])
            err = open('/tmp/portal.log', 'w')
            for service in ('pipewire', 'wireplumber'):
                subprocess.Popen([service], stdout=err, stderr=err)
            # KWin may have started the portal before it could reach KDE.
            subprocess.run(['pkill', '-f', 'libexec/xdg-desktop-portal'])
            time.sleep(1)
            for table, kind in (('screenshot', 'screenshot'), ('kde-authorized', 'remote-desktop'), ('kde-authorized', 'screencast')):
                subprocess.run(['gdbus', 'call', '--session', '-d', 'org.freedesktop.impl.portal.PermissionStore', '-o', '/org/freedesktop/impl/portal/PermissionStore',
                                '-m', 'org.freedesktop.impl.portal.PermissionStore.SetPermission', table, 'true', kind, '', "['yes']"], stdout=err, stderr=err)
            # Holds the clipboard that typing goes through on Plasma.
            subprocess.Popen(['plasmashell'], stdout=err, stderr=err)
            time.sleep(6)
    time.sleep(2)


def main(server, name):
    tmp = pathlib.Path(tempfile.mkdtemp())
    start(name, tmp)
    log = tmp / 'log'
    log.touch()
    (tmp / 'app.py').write_text(APP)
    subprocess.Popen([sys.executable, str(tmp / 'app.py'), str(log)], stderr=subprocess.DEVNULL)
    time.sleep(3)
    seen = lambda: [json.loads(line) for line in log.read_text().splitlines()]
    failed = []

    def check(what, ok, detail=''):
        print(('PASS ' if ok else 'FAIL ') + what, '' if ok and not detail else str(detail)[:1500], flush=True)
        ok or failed.append(what)

    check('test window opened', {'ready': True} in seen())
    rpc = Rpc(server)
    text, ms, _ = rpc.tool('list_windows')
    check('window list', 'hands-test' in text, f'{ms} ms' if 'hands-test' in text else text)
    text, ms, image = rpc.tool('screenshot')
    check('screenshot', image, f'{ms} ms' if image else text)

    def action(what, test, tool, **args):
        before = len(seen())
        text, ms, _ = rpc.tool(tool, **args)
        time.sleep(.6)
        new = seen()[before:]
        ok = test(new)
        check(what, ok, f'{ms} ms' if ok else f'{new} | {text}')

    action('left click', lambda new: any(e.get('press') == 1 for e in new), 'click', x=600, y=500)
    action('right click', lambda new: any(e.get('press') == 3 for e in new), 'click', x=600, y=500, button='right')
    action('scroll down', lambda new: any(e.get('scroll') == 'down' for e in new), 'scroll', x=600, y=500, direction='down')
    action('scroll up', lambda new: any(e.get('scroll') == 'up' for e in new), 'scroll', x=600, y=500, direction='up')

    def dragged(new):
        down = [e for e in new if e.get('press') == 1]
        up = [e for e in new if e.get('release') == 1]
        return down and up and abs(up[-1]['x'] - down[0]['x'] - 200) < 3 and abs(up[-1]['y'] - down[0]['y'] - 100) < 3
    action('drag', dragged, 'drag', start_x=400, start_y=400, end_x=600, end_y=500)
    entry_y = 40 if name in ('openbox', 'xfce', 'kde', 'labwc') else 35
    rpc.tool('click', x=600, y=entry_y)
    action('typing', lambda new: any(e.get('text') == 'Hello 123, Linux!' for e in new), 'type_text', text='Hello 123, Linux!')
    action('Enter key', lambda new: {'enter': True} in new, 'press_key', key='Return')
    if name == 'kde':
        # Typing is a paste there: a final newline is not the Enter key, and a
        # GTK 3 field forgets its selection when the clipboard changes.
        action('Ctrl+A, then delete', lambda new: new and new[-1].get('text') == '', 'run_batch',
               steps=[dict(tool='press_key', args=dict(key='ctrl+a')), dict(tool='press_key', args=dict(key='BackSpace'))])
    else:
        action('text ending in a newline', lambda new: {'enter': True} in new and any(e.get('text', '').endswith('two') for e in new), 'type_text', text='two\n')
        action('Ctrl+A then a letter', lambda new: new and new[-1].get('text') == 'x', 'run_batch',
               steps=[dict(tool='press_key', args=dict(key='ctrl+a')), dict(tool='type_text', args=dict(text='x'))])

    if name in ('openbox', 'xfce', 'kde'):
        if name == 'kde':
            # A second server plays the user: to the first one it is a stranger.
            other = Rpc(server)
            other.tool('screenshot')
            other.tool('scroll', x=700, y=300, direction='down')

        def user():
            time.sleep(1.2)
            if name == 'kde':
                other.tool('scroll', x=1000, y=300, direction='down')
            else:
                subprocess.run(['xdotool', 'mousemove', '1000', '300'])
        before = len(seen())
        thread = threading.Thread(target=user)
        thread.start()
        text, ms, _ = rpc.tool('run_batch', steps=[dict(tool='click', args=dict(x=500, y=500)), dict(sleep_ms=3000), dict(tool='click', args=dict(x=500, y=500))])
        thread.join()
        time.sleep(.5)
        presses = sum('press' in e for e in seen()[before:])
        check('stops when the user moves the mouse', 'the user moved the mouse' in text and presses == 1 and ms < 3000, f'{ms} ms, {presses} click' if presses == 1 else f'{text} {presses}')
        clean = [rpc.tool('run_batch', steps=[dict(tool='click', args=dict(x=300 + 90 * i, y=500)), dict(tool='drag', args=dict(start_x=300, start_y=300, end_x=700, end_y=400))])[0] for i in range(4)]
        check('no false stop', not any('user moved' in t for t in clean))
    else:
        print('NOTE stopping on the user\'s mouse is not checked here')

    def extra(program):
        proc = subprocess.Popen([sys.executable, str(tmp / 'app.py'), '/dev/null', program], stderr=subprocess.DEVNULL)
        time.sleep(2)
        return proc

    def red_share():
        from gi.repository import GdkPixbuf
        got = rpc.call('tools/call', dict(name='screenshot', arguments={}))
        image = next((b for b in got['content'] if b['type'] == 'image'), None)
        if not image:
            return None, ' '.join(b.get('text', '') for b in got['content'])
        loader = GdkPixbuf.PixbufLoader(); loader.write(base64.b64decode(image['data'])); loader.close()
        pix = loader.get_pixbuf(); data, step, n = pix.get_pixels(), pix.get_rowstride(), pix.get_n_channels()
        spots = [data[y * step + x * n:y * step + x * n + 3] for y in range(0, pix.get_height(), 8) for x in range(0, pix.get_width(), 8)]
        return sum(r > 150 and g < 60 and b < 60 for r, g, b in spots) / len(spots), ''
    proc = extra('ordinary')
    share, why = red_share()
    check('an ordinary window is in the picture', share and share > .3, share or why)
    proc.terminate(); proc.wait(); time.sleep(.5)
    proc = extra('keepassxc')
    share, why = red_share()
    check('a password app is not in the picture', share == 0 or 'place on the screen is not known' in why, why or share)
    proc.terminate(); proc.wait(); time.sleep(.5)
    proc = extra('polkit-gnome-authentication-agent-1')
    text, ms, _ = rpc.tool('click', x=600, y=500)
    check('no click while a permission window is open', 'asking the user for permission' in text, f'{ms} ms' if 'asking' in text else text)
    proc.terminate(); proc.wait(); time.sleep(.5)
    text, ms, _ = rpc.tool('click', x=600, y=500)
    check('clicks work again afterwards', 'asking the user' not in text, f'{ms} ms')
    print('RESULT', name, 'failed: ' + ', '.join(failed) if failed else 'all passed')
    return bool(failed)


sys.exit(main(sys.argv[1], sys.argv[2]))
