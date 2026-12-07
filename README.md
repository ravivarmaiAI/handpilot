# HandPilot

Control Windows with hand gestures, using nothing but a webcam.

HandPilot runs as a small always-on-top window showing your webcam feed with
your hand skeleton drawn over it. Hand landmarks are tracked in the browser
layer with MediaPipe Tasks Vision; recognised gestures are sent to a Python
backend that drives the real mouse, presses real keys, launches applications
and changes system settings through the Win32 API.

No cloud service, no account, no data leaves the machine. The camera frames
are processed locally and never uploaded.

## How it works

| Layer | File | Responsibility |
|---|---|---|
| UI + tracking | `handpilot.html` | Webcam capture and MediaPipe hand-landmark detection; classifies gestures and calls into the Python API |
| Host / bridge | `handpilot.py` | Serves the page on a local port (8770), hosts the pywebview window, exposes the `Api` object to JavaScript |
| Input driver | `winput.py` | Win32 `SendInput` wrappers — mouse movement, clicks, scrolling, key chords, media and system keys |

Gesture-to-action bindings live in `handpilot_settings.json`, so the mapping can
be changed without touching code:

```json
{
  "gestures": {
    "thumbs_up":   "system:volume_up",
    "shaka":       "system:screenshot",
    "swipe_left":  "system:switch_window",
    "rock":        "run:explorer.exe"
  },
  "tuning": { "smoothing": 0.35, "reach": 0.55, "hold_ms": 600 }
}
```

Four action types are supported: `system:` for built-in actions, `keys:` for key
chords such as `ctrl+tab`, `run:` for launching a program, and pointer control
driven directly by hand position.

The `tuning` block is what makes it usable in practice. Raw landmark positions
are jittery, so pointer movement is exponentially smoothed (`smoothing`), the
reachable screen area is scaled from a comfortable hand range (`reach`), and a
gesture must be held for `hold_ms` before it fires, which is what stops a hand
passing through a pose from triggering it by accident.

## Running it

Requires Python 3.11+ on Windows, and a webcam.

```bat
pip install -r requirements.txt
run.bat
```

To build a standalone executable with PyInstaller:

```bat
build.bat
```

## Notes

- Windows only — `winput.py` is built on the Win32 `SendInput` API.
- The camera cannot be shared, so close Teams, Zoom or any other app holding it.
- Runs alongside Sarr, a separate voice-agent project, on its own port and with
  its own settings file.

## License

MIT — see [LICENSE](LICENSE).
