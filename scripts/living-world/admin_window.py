"""Private ClassicUO window metadata only. No captions, pixels, input or other clients."""
import ctypes as c
from ctypes import wintypes as w

from observer_win import B, D, H, P, U, bind

THREAD = bind(U, "GetWindowThreadProcessId", D, H, P)
SHOWN = bind(U, "IsWindowVisible", B, H)
ENABLED = bind(U, "IsWindowEnabled", B, H)
HUNG = bind(U, "IsHungAppWindow", B, H)
MINIMIZED = bind(U, "IsIconic", B, H)
CLASS = bind(U, "GetClassNameW", c.c_int, H, w.LPWSTR, c.c_int)
OWNER = bind(U, "GetWindow", H, H, D)
CLIENT = bind(U, "GetClientRect", B, H, P)
WINDOW = bind(U, "GetWindowRect", B, H, P)
MONITOR = bind(U, "MonitorFromWindow", H, H, D)
INFO = bind(U, "GetMonitorInfoW", B, H, P)
AREA = bind(U, "SystemParametersInfoW", B, D, D, P, D)
MOVE = bind(U, "SetWindowPos", B, H, H, c.c_int, c.c_int, c.c_int, c.c_int, D)
FLASH = bind(U, "FlashWindowEx", B, P)
DWM = c.WinDLL("dwmapi", use_last_error=True)
ATTR = bind(DWM, "DwmGetWindowAttribute", w.LONG, H, D, P, D)
CALLBACK = c.WINFUNCTYPE(B, H, P)
ENUM = bind(U, "EnumWindows", B, CALLBACK, P)


class Monitor(c.Structure):
    _fields_ = [("size", D), ("display", w.RECT), ("work", w.RECT), ("flags", D)]


class Attention(c.Structure):
    _fields_ = [("size", D), ("hwnd", H), ("flags", D), ("count", D), ("timeout", D)]


def belongs(client, hwnd):
    pid = D()
    return bool(THREAD(hwnd, c.byref(pid)) and pid.value == client.pid and client.poll() is None)


def classify(client, hwnd):
    name = c.create_unicode_buffer(64)
    if not CLASS(hwnd, name, len(name)):
        return "unknown"
    if name.value == "#32770":
        return "dialog"
    if name.value != "SDL_app":
        return "other"
    if OWNER(hwnd, 4) or not ENABLED(hwnd) or HUNG(hwnd):
        return "blocked"
    if MINIMIZED(hwnd):
        return "minimized"
    cloak = D()
    if ATTR(hwnd, 14, c.byref(cloak), c.sizeof(cloak)) != 0 or cloak.value:
        return "cloaked"
    area = w.RECT()
    if not CLIENT(hwnd, c.byref(area)) or area.right < 320 or area.bottom < 200:
        return "small"
    if not belongs(client, hwnd):
        return "unknown"
    return "game"


def inspect(client):
    rows = []

    @CALLBACK
    def visit(hwnd, unused):
        try:
            if belongs(client, hwnd) and SHOWN(hwnd):
                rows.append((classify(client, hwnd), hwnd))
            return True
        except Exception:
            rows.append(("unknown", None))
            return False

    if not ENUM(visit, None):
        return "unknown", None
    if not rows:
        return "absent", None
    if any(kind == "dialog" for kind, _ in rows):
        return "dialog", None
    return rows[0] if len(rows) == 1 else ("ambiguous", None)


def in_view(bounds, work):
    return (min(bounds.right, work.right)-max(bounds.left, work.left) >= 320 and
            min(bounds.bottom, work.bottom)-max(bounds.top, work.top) >= 200)


def on_screen(hwnd):
    display = MONITOR(hwnd, 0)
    info = Monitor(size=c.sizeof(Monitor))
    bounds = w.RECT()
    return bool(display and INFO(display, c.byref(info)) and WINDOW(hwnd, c.byref(bounds)) and
                in_view(bounds, info.work))


def present(client, hwnd):
    bounds, area = w.RECT(), w.RECT()
    if not WINDOW(hwnd, c.byref(bounds)) or not AREA(48, 0, c.byref(area), 0):
        return False
    x = area.left + max(0, (area.right-area.left-bounds.right+bounds.left)//2)
    y = area.top + max(0, (area.bottom-area.top-bounds.bottom+bounds.top)//2)
    # One asynchronous placement on the main work area. No resize, activation,
    # input injection, desktop switch, topmost flag or action after notification.
    if inspect(client) != ("game", hwnd) or not belongs(client, hwnd):
        return False
    return bool(MOVE(hwnd, None, x, y, 0, 0, 0x4000 | 0x0200 | 0x0010 | 0x0001))


class Window:
    def __init__(self):
        self.handle = self.since = self.placed = None
        self.state = "absent"

    def sample(self, client, now, may_present):
        kind, hwnd = inspect(client)
        if kind != "game":
            self.handle = self.since = None
            self.state = kind
            return False
        if self.handle != hwnd:
            self.handle, self.since = hwnd, now
        if self.placed is None and may_present:
            if now-self.since < 750:
                self.state = "starting"
                return False
            self.placed = hwnd
            if not present(client, hwnd):
                self.state = "placement"
                self.since = None
                return False
            self.state, self.since = "placed", now
            return False
        if not on_screen(hwnd):
            self.state, self.since = "offscreen", None
            return False
        if self.since is None:
            self.since = now
        self.state = "stable" if now-self.since >= 1000 else "starting"
        return self.state == "stable"

    def cue(self, client):
        hwnd = self.handle
        if not hwnd or inspect(client) != ("game", hwnd) or not on_screen(hwnd) or not belongs(client, hwnd):
            return False
        # FLASHW_TRAY. Return value is the previous caption state.
        FLASH(c.byref(Attention(c.sizeof(Attention), hwnd, 2, 4, 0)))
        return True
