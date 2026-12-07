"""
HandPilot: control the whole Windows PC with hand gestures.

A small always-on-top window shows the webcam with your hand skeleton.
The page (handpilot.html) tracks your hands with MediaPipe and turns
gestures into calls on Api below, which move the real mouse, press real
keys, open apps, run commands and change system settings.

Separate from Sarr: its own exe, window, port (8770) and settings file
(handpilot_settings.json next to the exe).
"""
from __future__ import annotations

import json
import os
import sys
import threading
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))       # bundle dir when frozen
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import winput  # noqa: E402

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = HERE
SETTINGS_PATH = os.path.join(APP_DIR, "handpilot_settings.json")
LOG_PATH = os.path.join(APP_DIR, "handpilot.log")

PORT = 8770
URL = f"http://127.0.0.1:{PORT}/handpilot.html"

# Gesture -> action. Edit in the app's Settings, or in the JSON file.
DEFAULT_GESTURES = {
    "thumbs_up": "system:volume_up",
    "thumbs_down": "system:volume_down",
    "three": "system:start_menu",
    "four": "system:keyboard",
    "rock": "run:explorer.exe",
    "shaka": "system:screenshot",
    "swipe_left": "system:switch_window",
    "swipe_right": "keys:ctrl+tab",
    "swipe_up": "system:task_view",
    "swipe_down": "system:show_desktop",
}
DEFAULT_TUNING = {
    "smoothing": 0.35,      # 0.1 = very smooth/slow, 0.9 = raw/jittery
    "reach": 0.55,          # share of the camera frame mapped to the screen
    "scroll_speed": 1.0,
    "hold_ms": 600,         # how long a pose must be held to fire
    "hand": "any",          # any | right | left
}


def load_settings() -> dict:
    s = {"gestures": dict(DEFAULT_GESTURES), "tuning": dict(DEFAULT_TUNING)}
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        s["gestures"].update(saved.get("gestures") or {})
        s["tuning"].update(saved.get("tuning") or {})
    except FileNotFoundError:
        save_settings(s)
    except Exception as e:
        log(f"settings unreadable, using defaults: {e}")
    return s


def save_settings(s: dict) -> None:
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


def log(msg: str) -> None:
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg.rstrip() + "\n")
    except Exception:
        pass


class Api:
    """Called from handpilot.html through window.pywebview.api."""

    def __init__(self) -> None:
        self.settings = load_settings()
        self._dragging = False

    # mouse
    def move(self, x, y):
        winput.move_norm(float(x), float(y))

    def button(self, btn, down):
        winput.button(str(btn), bool(down))
        if btn == "left":
            self._dragging = bool(down)

    def click(self, btn="left", count=1):
        winput.click(str(btn), int(count))

    def scroll(self, dy, dx=0):
        winput.scroll(int(dy), int(dx))

    def release_all(self):
        if self._dragging:
            winput.button("left", False)
            self._dragging = False

    # gestures -> actions
    def gesture(self, name):
        action = self.settings["gestures"].get(str(name), "none")
        try:
            done = winput.do_action(action)
            return done or ""
        except Exception as e:
            log(f"{name} -> {action}: {e}")
            return f"error: {e}"

    def test_action(self, action):
        try:
            return winput.do_action(str(action)) or "nothing to do"
        except Exception as e:
            return f"error: {e}"

    # settings
    def get_settings(self):
        return self.settings

    def put_settings(self, data):
        try:
            g = dict(DEFAULT_GESTURES)
            g.update({k: str(v).strip() or "none"
                      for k, v in (data.get("gestures") or {}).items()})
            t = dict(DEFAULT_TUNING)
            for k, v in (data.get("tuning") or {}).items():
                if k == "hand":
                    t[k] = v if v in ("any", "right", "left") else "any"
                elif k in t:
                    t[k] = float(v)
            # check every action parses before saving
            for k, a in g.items():
                kind = a.partition(":")[0].lower()
                if a != "none" and kind not in ("keys", "system", "run", "shell"):
                    return f"Not saved: '{k}' has an unknown action '{a}'"
                if kind == "keys":
                    winput.parse_combo(a.partition(":")[2])
                if kind == "system" and a.partition(":")[2].strip() not in winput.SYSTEM:
                    return f"Not saved: unknown system action in '{k}'"
            self.settings = {"gestures": g, "tuning": t}
            save_settings(self.settings)
            return "Saved."
        except Exception as e:
            return f"Not saved: {e}"

    def camera_ready(self):
        """True once the camera auto-allow has been hooked (or tried)."""
        return _camera_tried

    def log(self, text):
        log(f"[page] {text}")

    def system_actions(self):
        return sorted(winput.SYSTEM)

    def reset_defaults(self):
        self.settings = {"gestures": dict(DEFAULT_GESTURES),
                         "tuning": dict(DEFAULT_TUNING)}
        save_settings(self.settings)
        return self.settings


api = Api()
window = None
_camera_hooked = False
_camera_tried = False


def _grant_camera():
    """Allow the webcam for HandPilot's own page without a prompt."""
    global _camera_hooked, _camera_tried
    if _camera_hooked:
        return
    try:
        from System import Action, EventHandler
        from Microsoft.Web.WebView2.Core import (
            CoreWebView2PermissionKind, CoreWebView2PermissionRequestedEventArgs,
            CoreWebView2PermissionState)
        form = window.native
        core = form.browser.webview.CoreWebView2

        def on_perm(sender, args):
            try:
                if (args.PermissionKind == CoreWebView2PermissionKind.Camera
                        and str(args.Uri).startswith(f"http://127.0.0.1:{PORT}")):
                    args.State = CoreWebView2PermissionState.Allow
            except Exception as e:
                log(f"permission handler: {e}")

        handler = EventHandler[CoreWebView2PermissionRequestedEventArgs](on_perm)
        form.Invoke(Action(lambda: core.add_PermissionRequested(handler)))
        _camera_hooked = True
        log("camera auto-allow hooked")
    except Exception as e:
        log(f"camera auto-grant unavailable: {e}")
    finally:
        _camera_tried = True


def _serve():
    """Serve the page on 127.0.0.1:8770. The port doubles as a single-instance lock."""
    import functools
    import http.server

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, *a):
            pass

    http.server.ThreadingHTTPServer.allow_reuse_address = False
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", PORT), functools.partial(Quiet, directory=HERE))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()


def _place_bottom_right(w, h):
    try:
        import ctypes
        u = ctypes.windll.user32
        sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        return max(0, sw - w - 16), max(0, sh - h - 56)
    except Exception:
        return None, None


def main():
    global window
    log(f"--- HandPilot start {__import__('time').strftime('%Y-%m-%d %H:%M:%S')}")
    try:
        _serve()
    except OSError:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            None, "HandPilot is already running.", "HandPilot", 0x40)
        return

    import webview
    w, h = 380, 560
    x, y = _place_bottom_right(w, h)
    window = webview.create_window(
        "HandPilot", URL, width=w, height=h, x=x, y=y, min_size=(320, 420),
        on_top=True, js_api=api, background_color="#0a0f0e")
    window.events.loaded += _grant_camera
    window.events.closing += api.release_all

    storage = os.path.join(os.environ.get("APPDATA", APP_DIR), "HandPilot", "webview")
    os.makedirs(storage, exist_ok=True)
    webview.start(debug=False, private_mode=False, storage_path=storage)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
        raise
