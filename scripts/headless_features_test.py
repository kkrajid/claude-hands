#!/usr/bin/env python3
"""Try drawing, privacy, notes, waits and saved tasks in a private GNOME session.

Usage: headless_features_test.py SERVER_BINARY OUTPUT_DIR
Like headless_visual_test.py, it does not touch the user's desktop.
"""
import json, os, pathlib, subprocess, sys, time

import headless_visual_test as base

APP = '''import sys, gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk
name, title, kind = sys.argv[1:4]
css = Gtk.CssProvider(); css.load_from_string('window { background: #c00000; }')
def up(app):
    w = Gtk.ApplicationWindow(application=app, title=title, default_width=500, default_height=400)
    Gtk.StyleContext.add_provider_for_display(w.get_display(), css, 800)
    box = Gtk.Box(orientation=1)
    button = Gtk.Button(label='Count 0'); n = [0]
    def pressed(b): n[0] += 1; b.set_label(f'Count {n[0]}')
    button.connect('clicked', pressed); box.append(button)
    if kind == 'files':
        box.append(Gtk.Entry()); box.append(Gtk.ListBox())
    w.set_child(box); w.present()
app = Gtk.Application(application_id=name); app.connect('activate', up); app.run()
'''


def inner(server, out):
    from gi.repository import GdkPixbuf, Gio, GLib
    log, procs = open(out/'session.log', 'w'), []
    def start(*cmd):
        procs.append(subprocess.Popen(cmd, stdout=log, stderr=log)); return procs[-1]
    failed = []
    def check(name, ok, detail=''):
        print('PASS' if ok else 'FAIL', name, str(detail)[:300])
        if not ok: failed.append(name)
    try:
        for schema, key, value in (('org.gnome.shell', 'enabled-extensions', f"['{base.UUID}']"),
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
        time.sleep(2)
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        def shell(code):
            return bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval', GLib.Variant('(s)', (code,)), None, 0, 5000, None).unpack()
        shell('Main.overview.hide()')
        rpc = base.Rpc(server, log); procs.append(rpc.p)
        app = pathlib.Path(os.environ['HOME'])/'app.py'; app.write_text(APP)
        def window(name, title, kind='plain'):
            proc = start('/usr/bin/python3', str(app), name, title, kind)
            end = time.monotonic()+10
            while title not in json.dumps(rpc.tool('list_windows')) and time.monotonic() < end: time.sleep(.1)
            time.sleep(1)
            print('page windows', [(w['title'], w['app_id'], w['wm_class'], w['focused']) for w in rpc.tool('list_windows')['windows']], proc.poll())
            return proc
        def close(proc):
            proc.terminate(); proc.wait(5); time.sleep(.7)
        def call(tool_, **args):
            got = rpc.call('tools/call', dict(name=tool_, arguments=args))
            return not got.get('isError'), ' '.join(c['text'] for c in got['content'] if c['type'] == 'text')
        def picture(name):
            path = out/name; path.unlink(missing_ok=True)
            ok, text = call('screenshot', screenshot_file_path=str(path), max_width=1280, max_height=800, max_bytes=8000000)
            if not path.exists(): return None, text
            return GdkPixbuf.Pixbuf.new_from_file(str(path)), text
        def share(pix, test):
            data, stride, chan = pix.get_pixels(), pix.get_rowstride(), pix.get_n_channels()
            spots = [(x, y) for y in range(0, pix.get_height(), 4) for x in range(0, pix.get_width(), 4)]
            return sum(test(*data[y*stride+x*chan:y*stride+x*chan+3]) for x, y in spots)/len(spots)
        red = lambda r, g, b: r > 150 and g < 40 and b < 40
        black = lambda r, g, b: r == g == b == 0

        plain = window('test.Counter', 'Counter')
        end = time.monotonic()+5; seen = 0
        while seen < .1 and time.monotonic() < end:
            pix, _ = picture('plain.png'); seen = share(pix, red)
        check('an ordinary window is in the picture', seen > .1, seen)
        click = dict(tool='click', args=dict(wm_class='test.Counter', role='button', name='Count'))
        look = dict(tool='get_app_state', args=dict(wm_class='test.Counter', include_screenshot=False))
        began = time.monotonic()
        ok, text = call('run_batch', steps=[look, click, dict(wait_still_ms=5000), look], save_as='Count Up')
        took = time.monotonic()-began
        check('batch waits for a still screen and saves', ok and 'saved as' in text and 'Count 1' in text, f'{took:.2f}s ' + text[-200:])
        check('the wait ended early', took < 4, f'{took:.2f}s')
        ok, text = call('saved_task', action='list'); check('saved task is listed', 'count up' in text, text)
        ok, text = call('saved_task', action='run', name='count-up'); check('saved task runs again', ok and 'Count 2' in text, text[-300:])
        ok, text = call('run_batch', steps=[dict(tool='click', args=dict(element_index=1))], save_as='bad'); check('a step by number is not saved', not ok and 'element_index' in text, text)
        ok, text = call('saved_task', action='delete', name='count up'); check('saved task is deleted', ok and 'count up' not in call('saved_task', action='list')[1], text)

        notes = pathlib.Path(os.environ['XDG_CONFIG_HOME'])/'claude-hands/notes.json'; notes.parent.mkdir(exist_ok=True)
        notes.write_text(json.dumps({'test.Counter': ['Count slowly'], 'test.Other': ['Not here']}))
        got = rpc.tool('get_app_state', wm_class='test.Counter', include_screenshot=False).get('user_notes')
        check('notes of this app only', got == ['Count slowly'], got)

        marks = [dict(kind='circle', x=300, y=200, width=200, height=150, text='ഇവിടെ'), dict(kind='arrow', x=900, y=600, to_x=700, to_y=450, text='Press this'),
                 dict(kind='box', x=20, y=60, width=150, height=80), dict(kind='label', x=900, y=100, text='Hello')]
        ok, text = call('point_out', marks=marks, seconds=30); check('marks are drawn', ok, text)
        time.sleep(.5); base.shot(out/'marks.png')
        pen = lambda r, g, b: r > 200 and 20 < g < 70 and 30 < b < 90
        drawn = share(GdkPixbuf.Pixbuf.new_from_file(str(out/'marks.png')), pen)
        check('marks are visible', drawn > .002, drawn)
        ok, text = call('click', wm_class='test.Counter', role='button', name='Count'); check('marks do not take clicks', ok, text[:200])
        call('point_out', marks=[]); time.sleep(.3); base.shot(out/'cleared.png')
        left = share(GdkPixbuf.Pixbuf.new_from_file(str(out/'cleared.png')), pen); check('marks go away', left < .0005, left)
        ok, text = call('point_out', marks=[dict(kind='arrow', x=1, y=1)]); check('incomplete mark is refused', not ok, text)

        shell("(async () => { const {ModalDialog} = await import('resource:///org/gnome/shell/ui/modalDialog.js'); globalThis.testDialog = new ModalDialog(); testDialog.open(); })()")
        time.sleep(1)
        ok, text = call('press_key', key='a'); check('no key goes into a system dialog', not ok and 'asking the user' in text, text)
        ok, text = call('run_batch', steps=[click]); check('nor from a batch', not ok and 'asking the user' in text, text[:300])
        shell('testDialog.close(); testDialog.destroy()'); time.sleep(.7)
        ok, text = call('click', wm_class='test.Counter', role='button', name='Count'); check('works again after the dialog', ok, text[:200])

        prompt = window('org.freedesktop.impl.portal.desktop.gnome', 'Share screen')
        ok, text = call('click', wm_class='test.Counter', role='button', name='Count'); check('no input while a permission window is open', not ok and 'Share screen' in text, text[:300])
        close(prompt)
        files = window('org.freedesktop.impl.portal.desktop.gtk', 'Open File', 'files')
        ok, text = call('click', wm_class='test.Counter', role='button', name='Count'); check('a file dialog does not block', ok, text[:300])
        close(files); close(plain)

        secret = window('org.keepassxc.KeePassXC', 'Passwords')
        pix, text = picture('secret.png')
        check('a password app is black', pix and share(pix, red) < .001 and share(pix, black) > .1, (pix and (share(pix, red), share(pix, black)), text[:200]))
        ok, text = call('get_app_state', wm_class='org.keepassxc.KeePassXC', include_screenshot=False)
        check('its contents are not read', 'Count 0' not in text and 'keeps passwords' in text, text[:300])
        ok, text = call('get_app_state', include_screenshot=False)
        check('nor with the whole desktop', 'Count 0' not in text, text[:200])
        shell('Main.overview.show()'); time.sleep(1)
        ok, text = call('screenshot'); check('no picture of the overview with a password app', not ok and 'overview' in text, text[:300])
        shell('Main.overview.hide()'); time.sleep(1)
        front = window('test.Front', 'Front')
        pix, _ = picture('covered.png'); check('the window in front of it stays visible', pix and share(pix, red) > .1, pix and share(pix, red))
        print('failed:', failed)
        if failed: raise SystemExit(1)
    finally:
        for p in reversed(procs): p.terminate()
        for p in procs:
            try: p.wait(5)
            except subprocess.TimeoutExpired: p.kill()


if sys.argv[1] == '--inner':
    inner(sys.argv[2], pathlib.Path(sys.argv[3]))
else:
    base.__file__ = __file__
    sys.exit(base.outer(pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()))
