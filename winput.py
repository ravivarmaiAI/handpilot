"""
HandPilot Windows input: real mouse, keyboard and system actions.

Pure ctypes (SendInput), no extra packages. Every action runs at once,
with no confirmation, as Ravi asked.

Action strings (used in handpilot_settings.json):
    keys:ctrl+c            press a key combo
    system:volume_up       see SYSTEM below
    run:notepad.exe        open a program, file, folder or URL
    shell:<command>        run a PowerShell command (hidden window)
    none                   do nothing
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import time
from ctypes import wintypes

IS_WIN = os.name == "nt"
if IS_WIN:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x01000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x0001, 0x0002


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def _send(*inputs: INPUT) -> None:
    if not IS_WIN or not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> INPUT:
    i = INPUT(type=INPUT_MOUSE)
    i.mi = MOUSEINPUT(dx, dy, ctypes.c_ulong(data & 0xFFFFFFFF).value, flags, 0, 0)
    return i


def _key(vk: int, up: bool) -> INPUT:
    i = INPUT(type=INPUT_KEYBOARD)
    flags = KEYEVENTF_KEYUP if up else 0
    if vk in EXTENDED:
        flags |= KEYEVENTF_EXTENDEDKEY
    i.ki = KEYBDINPUT(vk, 0, flags, 0, 0)
    return i


# ---- mouse --------------------------------------------------------------------

def move_norm(x: float, y: float) -> None:
    """Move the cursor to (x, y) in 0..1 across every monitor."""
    x = min(1.0, max(0.0, x))
    y = min(1.0, max(0.0, y))
    _send(_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
                 int(x * 65535), int(y * 65535)))


_BTN = {"left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
        "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
        "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP)}


def button(btn: str, down: bool) -> None:
    d, u = _BTN.get(btn, _BTN["left"])
    _send(_mouse(d if down else u))


def click(btn: str = "left", count: int = 1) -> None:
    d, u = _BTN.get(btn, _BTN["left"])
    for _ in range(max(1, count)):
        _send(_mouse(d), _mouse(u))
        time.sleep(0.03)


def scroll(dy: int, dx: int = 0) -> None:
    """dy > 0 scrolls up (content moves down), like a mouse wheel."""
    if dy:
        _send(_mouse(MOUSEEVENTF_WHEEL, data=int(dy)))
    if dx:
        _send(_mouse(MOUSEEVENTF_HWHEEL, data=int(dx)))


# ---- keyboard -------------------------------------------------------------------

VK = {
    "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
    "tab": 0x09, "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
    "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "printscreen": 0x2C, "capslock": 0x14, "apps": 0x5D,
    "volume_mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
    "media_next": 0xB0, "media_prev": 0xB1, "media_stop": 0xB2,
    "media_play_pause": 0xB3, "browser_back": 0xA6, "browser_forward": 0xA7,
    "plus": 0xBB, "minus": 0xBD, "comma": 0xBC, "period": 0xBE,
}
VK.update({f"f{n}": 0x6F + n for n in range(1, 25)})
VK.update({chr(c): c for c in range(ord("0"), ord("9") + 1)})
VK.update({chr(c).lower(): c for c in range(ord("A"), ord("Z") + 1)})

EXTENDED = {0x5B, 0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28,
            0x2C, 0x5D, 0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3, 0xA6, 0xA7}


def parse_combo(combo: str) -> list[int]:
    keys = []
    for part in combo.lower().replace(" ", "").split("+"):
        if not part:
            continue
        if part not in VK:
            raise ValueError(f"unknown key '{part}'")
        keys.append(VK[part])
    return keys


def press(combo: str) -> None:
    """Press a combo like 'ctrl+shift+esc' and release it in reverse order."""
    keys = parse_combo(combo)
    _send(*[_key(k, False) for k in keys], *[_key(k, True) for k in reversed(keys)])


def hold_keys(combo: str, down: bool) -> None:
    keys = parse_combo(combo)
    _send(*[_key(k, not down) for k in (keys if down else reversed(keys))])


# ---- system ----------------------------------------------------------------------

def _hidden(cmd: list[str]) -> None:
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _lock() -> None:
    if IS_WIN:
        user32.LockWorkStation()


def _sleep() -> None:
    if IS_WIN:
        ctypes.WinDLL("powrprof").SetSuspendState(False, True, False)


SYSTEM = {
    "volume_up": lambda: press("volume_up"),
    "volume_down": lambda: press("volume_down"),
    "mute": lambda: press("volume_mute"),
    "play_pause": lambda: press("media_play_pause"),
    "next_track": lambda: press("media_next"),
    "prev_track": lambda: press("media_prev"),
    "show_desktop": lambda: press("win+d"),
    "task_view": lambda: press("win+tab"),
    "switch_window": lambda: press("alt+tab"),
    "close_window": lambda: press("alt+f4"),
    "minimize": lambda: press("win+down"),
    "maximize": lambda: press("win+up"),
    "start_menu": lambda: press("win"),
    "screenshot": lambda: press("win+shift+s"),
    "keyboard": lambda: run("osk.exe"),
    "task_manager": lambda: press("ctrl+shift+esc"),
    "lock": _lock,
    "sleep": _sleep,
    "shutdown": lambda: _hidden(["shutdown", "/s", "/t", "0"]),
    "restart": lambda: _hidden(["shutdown", "/r", "/t", "0"]),
    "sign_out": lambda: _hidden(["shutdown", "/l"]),
}


def run(target: str) -> None:
    """Open a program, file, folder or URL, like typing it into Win+R."""
    target = os.path.expandvars(target.strip())
    if IS_WIN:
        try:
            os.startfile(target)
            return
        except OSError:
            pass
    _hidden(["cmd", "/c", "start", "", target])


def shell(command: str) -> None:
    _hidden(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", command])


def do_action(action: str) -> str:
    """Run one action string. Returns a short description for the status line."""
    action = (action or "").strip()
    if not action or action == "none":
        return ""
    kind, _, arg = action.partition(":")
    kind = kind.strip().lower()
    arg = arg.strip()
    if kind == "keys":
        press(arg)
        return f"keys {arg}"
    if kind == "system":
        fn = SYSTEM.get(arg)
        if not fn:
            raise ValueError(f"unknown system action '{arg}'")
        fn()
        return arg.replace("_", " ")
    if kind == "run":
        run(arg)
        return f"opened {arg}"
    if kind == "shell":
        shell(arg)
        return "ran command"
    raise ValueError(f"unknown action '{action}'")
