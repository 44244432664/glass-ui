#!/usr/bin/env python3
"""XWayland check on the LIVE session (nested Xwayland cannot start without systemd).

Opens a small pure-X11 window (xlogo) for a few seconds, drives it with standard EWMH
requests (maximize, fullscreen, close) and checks what the X11 client sees. Changes no
settings. Requires Ubuntu Glass ACTIVE. Run: python3 -I src/tests/liveXwayland.py
"""
import ctypes
import re
import subprocess
import sys
import time

TITLE = 'glass-xwayland-live'
UUID = 'ubuntu-glass@Luma'
passed = 0


def check(ok, label):
    global passed
    if not ok:
        raise SystemExit(f'FAIL {label}')
    passed += 1
    print(f'PASS {label}')


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout


def prop(target, name):
    return run('xprop', *target, name)


def numbers(text):
    return [int(n) for n in re.findall(r'-?\d+', text.split('=', 1)[-1])]


def geometry(wid):
    info = run('xwininfo', '-id', wid)

    def get(key):
        return int(re.search(rf'{key}:\s+(-?\d+)', info).group(1))
    return get('Absolute upper-left X'), get('Absolute upper-left Y'), get('Width'), get('Height')


class XClientMessageEvent(ctypes.Structure):
    _fields_ = [('type', ctypes.c_int), ('serial', ctypes.c_ulong), ('send_event', ctypes.c_int),
                ('display', ctypes.c_void_p), ('window', ctypes.c_ulong), ('message_type', ctypes.c_ulong),
                ('format', ctypes.c_int), ('data', ctypes.c_long * 5)]


class XEvent(ctypes.Union):
    _fields_ = [('xclient', XClientMessageEvent), ('pad', ctypes.c_long * 24)]


x11 = ctypes.CDLL('libX11.so.6')
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XInternAtom.restype = ctypes.c_ulong
x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
x11.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.POINTER(XEvent)]
x11.XFlush.argtypes = [ctypes.c_void_p]
display = x11.XOpenDisplay(None)
if not display:
    sys.exit('cannot open the X display (is DISPLAY set to the live Xwayland?)')
root = x11.XDefaultRootWindow(display)


def atom(name):
    return x11.XInternAtom(display, name.encode(), 0)


def wm_message(wid, message, *data):
    ev = XEvent()
    ev.xclient.type = 33  # ClientMessage
    ev.xclient.send_event = 1
    ev.xclient.window = int(wid, 16)
    ev.xclient.message_type = atom(message)
    ev.xclient.format = 32
    for i, value in enumerate(data):
        ev.xclient.data[i] = value
    x11.XSendEvent(display, root, 0, (1 << 20) | (1 << 19), ctypes.byref(ev))
    x11.XFlush(display)


def wm_state(wid, action, *states):
    wm_message(wid, '_NET_WM_STATE', action, *[atom(s) for s in states], 1)


def wait_for(fn, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.1)
    return False


check('State: ACTIVE' in run('gnome-extensions', 'info', UUID), 'Ubuntu Glass is ACTIVE on the live session')
started = time.strftime('%Y-%m-%d %H:%M:%S')
check('GNOME Shell' in prop(['-id', prop(['-root'], '_NET_SUPPORTING_WM_CHECK').split()[-1]], '_NET_WM_NAME'),
      'X11 clients see GNOME Shell as the window manager')
work = numbers(prop(['-root'], '_NET_WORKAREA'))[:4]
check(work[1] == 40, f'X11 work area starts below the 40 px bar (_NET_WORKAREA={work})')

app = subprocess.Popen(['xlogo', '-title', TITLE, '-geometry', '320x200+300+300'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    wid = None

    def find():
        global wid
        # The client window, not Mutter's frame window (which copies the title).
        m = re.search(rf'(0x[0-9a-f]+) "{TITLE}": \("xlogo" "XLogo"\)', run('xwininfo', '-root', '-tree'))
        wid = m.group(1) if m else None
        return bool(wid) and 'IsViewable' in run('xwininfo', '-id', wid)
    check(wait_for(find), 'xlogo (pure X11) window is mapped and viewable')
    check(wait_for(lambda: 'Normal' in prop(['-id', wid], 'WM_STATE')), 'window is managed by the window manager (WM_STATE Normal)')
    top = numbers(prop(['-id', wid], '_NET_FRAME_EXTENTS'))[2]

    wm_state(wid, 1, '_NET_WM_STATE_MAXIMIZED_VERT', '_NET_WM_STATE_MAXIMIZED_HORZ')
    check(wait_for(lambda: 'MAXIMIZED_VERT' in prop(['-id', wid], '_NET_WM_STATE')), 'maximize request honoured')
    time.sleep(0.5)
    x, y, w, h = geometry(wid)
    check(y - top == work[1] and w == work[2], f'maximized X11 window fills the work area (frame top y={y - top}, width {w})')

    wm_state(wid, 0, '_NET_WM_STATE_MAXIMIZED_VERT', '_NET_WM_STATE_MAXIMIZED_HORZ')
    wm_state(wid, 1, '_NET_WM_STATE_FULLSCREEN')
    check(wait_for(lambda: 'FULLSCREEN' in prop(['-id', wid], '_NET_WM_STATE')), 'fullscreen request honoured')
    time.sleep(0.5)
    x, y, w, h = geometry(wid)
    screen = [int(n) for n in re.search(r'dimensions:\s+(\d+)x(\d+)', run('xdpyinfo')).groups()]
    check((x, y) == (0, 0) and [w, h] == screen, f'fullscreen X11 window covers the screen ({w}x{h} at {x},{y})')
    wm_state(wid, 0, '_NET_WM_STATE_FULLSCREEN')
    check(wait_for(lambda: 'FULLSCREEN' not in prop(['-id', wid], '_NET_WM_STATE')), 'leaving fullscreen honoured')

    wm_message(wid, '_NET_CLOSE_WINDOW', 0, 2)
    check(wait_for(lambda: app.poll() is not None), 'close request ends the X11 app')
finally:
    if app.poll() is None:
        app.terminate()

journal = run('journalctl', '-b', f'_PID={run("pgrep", "-xo", "gnome-shell").strip()}', '--since', started,
              '--no-pager', '-o', 'cat')
ours = [line for line in journal.splitlines() if 'ubuntu-glass' in line]
check(not [line for line in ours if re.search(r'error|warn|critical', line, re.I)],
      f'no ubuntu-glass warnings/errors in the live journal during the test ({len(ours)} lines)')
print(f'LIVE XWAYLAND PASS ({passed} checks)')
