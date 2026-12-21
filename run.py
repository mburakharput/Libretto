"""Desktop launcher for Libretto with saved window bounds and clean auto-shutdown."""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
import uvicorn

from app import db
from app.main import app as fastapi_app

HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}"


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0


def _has_libretto_window() -> bool:
    if sys.platform != "win32":
        return True
    try:
        user32 = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def enum_cb(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    if "Libretto" in buf.value:
                        found.append(hwnd)
                        return False
            return True

        user32.EnumWindows(enum_cb, 0)
        return bool(found)
    except Exception:
        return True


def _load_window_flags() -> list[str]:
    try:
        db.init_db()
        raw = db.get_setting("window_state", "")
        if raw:
            st = json.loads(raw)
            if st.get("maximized"):
                return ["--start-maximized"]
            w = max(840, int(st.get("width", 1380)))
            h = max(640, int(st.get("height", 880)))
            return [f"--window-size={w},{h}"]
    except Exception:
        pass
    return ["--window-size=1380,880"]


def _open_app_window(delay: float = 1.0) -> None:
    if delay > 0:
        time.sleep(delay)
    win_flags = _load_window_flags()
    for browser in ("msedge", "chrome"):
        exe = shutil.which(browser)
        if not exe:
            for candidate in (
                rf"C:\Program Files (x86)\Microsoft\Edge\Application\{browser}.exe",
                rf"C:\Program Files\Microsoft\Edge\Application\{browser}.exe",
                rf"C:\Program Files\Google\Chrome\Application\{browser}.exe",
            ):
                if shutil.which(candidate):
                    exe = candidate
                    break
        if exe:
            try:
                subprocess.Popen([exe, f"--app={URL}", *win_flags])
                return
            except Exception:
                pass
    webbrowser.open(URL)


def _watch_window_and_shutdown(server: uvicorn.Server) -> None:
    """Wait until the Libretto window appears, then cleanly shut down server once closed."""
    if sys.platform != "win32":
        return
    # Give browser up to 15s to appear
    seen_window = False
    for _ in range(30):
        time.sleep(0.5)
        if _has_libretto_window():
            seen_window = True
            break
    if not seen_window:
        return

    # Monitor until window is closed for 2.5 consecutive seconds
    absent_ticks = 0
    while not server.should_exit:
        time.sleep(0.5)
        if _has_libretto_window():
            absent_ticks = 0
        else:
            absent_ticks += 1
            if absent_ticks >= 5:
                server.should_exit = True
                return


def main() -> None:
    if _is_port_open(HOST, PORT):
        _open_app_window(delay=0)
        return

    config = uvicorn.Config(fastapi_app, host=HOST, port=PORT, log_level="warning")
    server = uvicorn.Server(config)

    threading.Thread(target=_open_app_window, kwargs={"delay": 0.9}, daemon=True).start()
    threading.Thread(target=_watch_window_and_shutdown, args=(server,), daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
