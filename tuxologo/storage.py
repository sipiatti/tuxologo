"""Persistent 6-slot storage, settings, and native Linux file dialogs."""
from __future__ import annotations

from datetime import datetime
import json
import os
import shutil
import subprocess
import sys
import time

NUM_SLOTS = 6


def default_data_dir() -> str:
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(xdg, "tuxologo")


class SlotStorage:
    """Manages 6 persistent Logo program slots and user preferences in JSON."""

    def __init__(self, data_dir: str | None = None):
        self.data_dir = data_dir or default_data_dir()
        self.slots_path = os.path.join(self.data_dir, "slots.json")
        self.settings_path = os.path.join(self.data_dir, "settings.json")
        self.slots: list[dict[str, str]] = [
            {"code": "", "title": "", "updated": ""} for _ in range(NUM_SLOTS)
        ]
        self.settings: dict = {
            "lang": "hu",
            "sfx": True,
            "music": False,
            "grid": True,
            "speed_idx": 1,
        }
        self.load()

    def load(self) -> None:
        if os.path.exists(self.slots_path):
            try:
                with open(self.slots_path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, list):
                    for i in range(min(NUM_SLOTS, len(raw))):
                        item = raw[i]
                        if isinstance(item, dict):
                            self.slots[i] = {
                                "code": str(item.get("code", "")),
                                "title": str(item.get("title", "")),
                                "updated": str(item.get("updated", "")),
                            }
            except Exception:
                pass
        if os.path.exists(self.settings_path):
            try:
                with open(self.settings_path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict):
                    self.settings.update(raw)
            except Exception:
                pass

    def save_slots(self) -> None:
        os.makedirs(self.data_dir, exist_ok=True)
        tmp = self.slots_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.slots, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.slots_path)

    def save_settings(self) -> None:
        os.makedirs(self.data_dir, exist_ok=True)
        tmp = self.settings_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.settings, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.settings_path)

    def set_slot(self, index: int, code: str, title: str = "") -> None:
        if not (0 <= index < NUM_SLOTS):
            raise IndexError("Slot index out of range")
        if not title:
            for line in code.splitlines():
                s = line.strip().lstrip(";#/").strip()
                if s:
                    title = s[:36]
                    break
        self.slots[index] = {
            "code": code,
            "title": title,
            "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self.save_slots()

    def get_slot(self, index: int) -> dict[str, str]:
        return self.slots[index]

    def has_code(self, index: int) -> bool:
        return bool(self.slots[index].get("code", "").strip())


# --- Native Linux file dialogs (zenity with tkinter-subprocess fallback) ---

def _wait_proc(proc: subprocess.Popen[str], on_wait: Callable[[], None] | None, timeout: float = 300.0) -> tuple[int, str]:
    deadline = time.monotonic() + timeout
    while proc.poll() is None:
        if time.monotonic() > deadline:
            proc.kill()
            proc.communicate()
            return -1, ""
        if on_wait is not None:
            on_wait()
        else:
            time.sleep(0.03)
    out, _ = proc.communicate()
    return proc.returncode, (out or "").strip()


def _run_zenity(args: list[str], on_wait: Callable[[], None] | None = None) -> str | None:
    if not shutil.which("zenity"):
        return None
    try:
        proc = subprocess.Popen(
            ["zenity", "--modal", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        rc, out = _wait_proc(proc, on_wait)
        if rc == 0:
            return out or None
        if rc == 1:
            return ""  # User cancelled
        return None
    except Exception:
        return None


def _run_tk_dialog(
    mode: str,
    title: str,
    filetypes: list[tuple[str, str]],
    defaultextension: str = "",
    initialfile: str = "",
    on_wait: Callable[[], None] | None = None,
) -> str | None:
    script = "\n".join([
        "import json, sys, tkinter as tk",
        "from tkinter import filedialog",
        "cfg = json.loads(sys.argv[1])",
        "root = tk.Tk()",
        "root.withdraw()",
        "root.attributes('-topmost', True)",
        "fn = filedialog.askopenfilename if cfg['mode'] == 'open' else filedialog.asksaveasfilename",
        "kw = {'title': cfg['title'], 'filetypes': [tuple(x) for x in cfg['filetypes']]}",
        "if cfg['mode'] == 'save':",
        "    kw.update({'defaultextension': cfg['defaultextension'], 'initialfile': cfg['initialfile']})",
        "res = fn(**kw)",
        "root.destroy()",
        "print(res or '')",
    ])
    payload = json.dumps({
        "mode": mode,
        "title": title,
        "filetypes": filetypes,
        "defaultextension": defaultextension,
        "initialfile": initialfile,
    })
    try:
        proc = subprocess.Popen(
            [sys.executable, "-c", script, payload],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        rc, out = _wait_proc(proc, on_wait)
        if rc == 0:
            return out or None
        return None
    except Exception:
        return None


def ask_open_code_file(lang: str = "hu", on_wait: Callable[[], None] | None = None) -> str | None:
    title = "TuxoLogo program megnyitása" if lang == "hu" else "Open TuxoLogo program"
    res = _run_zenity([
        "--file-selection",
        f"--title={title}",
        "--file-filter=TuxoLogo (*.tlogo *.logo *.txt) | *.tlogo *.logo *.txt",
        "--file-filter=All files | *",
    ], on_wait=on_wait)
    if res is not None:
        return res or None
    return _run_tk_dialog(
        "open",
        title,
        [("TuxoLogo", "*.tlogo *.logo *.txt"), ("All files", "*.*")],
        on_wait=on_wait,
    )


def ask_save_code_file(lang: str = "hu", on_wait: Callable[[], None] | None = None) -> str | None:
    title = "TuxoLogo program mentése" if lang == "hu" else "Save TuxoLogo program"
    res = _run_zenity([
        "--file-selection",
        "--save",
        f"--title={title}",
        "--filename=program.tlogo",
        "--file-filter=TuxoLogo (*.tlogo *.logo *.txt) | *.tlogo *.logo *.txt",
    ], on_wait=on_wait)
    if res is not None:
        if not res:
            return None
        if not os.path.splitext(res)[1]:
            res += ".tlogo"
        return res
    return _run_tk_dialog(
        "save",
        title,
        [("TuxoLogo", "*.tlogo"), ("Logo", "*.logo"), ("Text", "*.txt")],
        defaultextension=".tlogo",
        initialfile="program.tlogo",
        on_wait=on_wait,
    )


def ask_save_png_file(lang: str = "hu", on_wait: Callable[[], None] | None = None) -> str | None:
    title = "Kép mentése PNG-be" if lang == "hu" else "Save Drawing as PNG"
    res = _run_zenity([
        "--file-selection",
        "--save",
        f"--title={title}",
        "--filename=tuxologo.png",
        "--file-filter=PNG (*.png) | *.png",
    ], on_wait=on_wait)
    if res is not None:
        if not res:
            return None
        if not res.lower().endswith(".png"):
            res += ".png"
        return res
    return _run_tk_dialog(
        "save",
        title,
        [("PNG image", "*.png")],
        defaultextension=".png",
        initialfile="tuxologo.png",
        on_wait=on_wait,
    )
