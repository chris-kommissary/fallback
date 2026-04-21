#!/usr/bin/env python3
"""
fallback_widget.py — Toggle ANTHROPIC_API_KEY for Claude Code billing fallback.

Source of truth for "fallback state" is the Windows user-level registry
(HKCU\\Environment\\ANTHROPIC_API_KEY). state.json is a metadata/audit mirror.

Flip ON:  prompt for CRANKY_KEY (if needed), read API key from Cranky,
          setx ANTHROPIC_API_KEY <value>, broadcast WM_SETTINGCHANGE.
Flip OFF: reg delete HKCU\\Environment /F /V ANTHROPIC_API_KEY, broadcast.

New Claude Code sessions (any fresh shell launched after the flip) inherit
the updated env var per Claude Code's documented auth precedence.
"""

import os
import sys
import json
import subprocess
import ctypes
import tkinter as tk
from tkinter import messagebox, simpledialog
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "state.json"
CRANKY_PY = Path(r"C:\Users\ctgau\dev\koko\library\0-system\credentials\cranky.py")
ENV_VAR = "ANTHROPIC_API_KEY"

GREEN = "#2ecc71"
GRAY = "#95a5a6"
DARK = "#2c3e50"
WARN = "#d68910"
RED = "#c0392b"


def read_state():
    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def write_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def registry_has_var(name):
    result = subprocess.run(
        ["reg", "query", "HKCU\\Environment", "/v", name],
        capture_output=True, text=True,
    )
    return result.returncode == 0


def registry_get_value(name):
    result = subprocess.run(
        ["reg", "query", "HKCU\\Environment", "/v", name],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        return None
    for line in result.stdout.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 3 and parts[0] == name:
            return parts[2]
    return None


def registry_set_var(name, value):
    subprocess.run(
        ["setx", name, value],
        capture_output=True, text=True, check=True,
    )


def registry_delete_var(name):
    subprocess.run(
        ["reg", "delete", "HKCU\\Environment", "/F", "/V", name],
        capture_output=True, text=True,
    )


def broadcast_env_change():
    HWND_BROADCAST = 0xFFFF
    WM_SETTINGCHANGE = 0x1A
    SMTO_ABORTIFHUNG = 0x0002
    result = ctypes.c_long()
    ctypes.windll.user32.SendMessageTimeoutW(
        HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment",
        SMTO_ABORTIFHUNG, 5000, ctypes.byref(result),
    )


def cranky_read(name, cranky_key):
    env = os.environ.copy()
    env["CRANKY_KEY"] = cranky_key
    result = subprocess.run(
        [sys.executable, str(CRANKY_PY), "read", name],
        capture_output=True, text=True, env=env,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "cranky read failed")
    return result.stdout.strip()


class FallbackWidget:
    def __init__(self, root):
        self.root = root
        self.cranky_key = os.environ.get("CRANKY_KEY")
        self.state = read_state()

        root.title("Fallback")
        root.geometry("380x340")
        root.resizable(False, False)
        icon_path = HERE / "fallback.ico"
        if icon_path.exists():
            try:
                root.iconbitmap(default=str(icon_path))
            except Exception:
                pass

        frame = tk.Frame(root, padx=24, pady=20)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            frame, text="ANTHROPIC API FALLBACK",
            font=("Segoe UI", 11, "bold"), fg=DARK,
        ).pack(pady=(0, 14))

        self.status_label = tk.Label(
            frame, text="OFF", font=("Segoe UI", 26, "bold"),
            fg="white", bg=GRAY, width=10, pady=10,
        )
        self.status_label.pack(pady=(0, 14))

        self.toggle_button = tk.Button(
            frame, text="Turn ON",
            font=("Segoe UI", 11), width=20,
            command=self.on_toggle,
        )
        self.toggle_button.pack(pady=(0, 12))

        self.key_label = tk.Label(
            frame, text=f"Key: {self.state.get('key_name', 'anthropic_api_key_general')}",
            font=("Segoe UI", 9), fg=DARK,
        )
        self.key_label.pack()

        tk.Label(
            frame,
            text="Applies to NEW Claude Code sessions.\nClose & reopen Claude Code after flipping.",
            font=("Segoe UI", 8), fg=WARN, justify=tk.CENTER,
        ).pack(pady=(12, 0))

        self.status_msg = tk.Label(frame, text="", font=("Segoe UI", 8), fg="gray")
        self.status_msg.pack(pady=(10, 0))

        self.refresh()

    def refresh(self):
        is_on = registry_has_var(ENV_VAR)
        if is_on:
            self.status_label.config(text="ON", bg=GREEN)
            self.toggle_button.config(text="Turn OFF")
        else:
            self.status_label.config(text="OFF", bg=GRAY)
            self.toggle_button.config(text="Turn ON")
        if self.state.get("enabled") != is_on:
            self.state["enabled"] = is_on
            write_state(self.state)

    def ensure_cranky_key(self):
        if self.cranky_key:
            return self.cranky_key
        key = simpledialog.askstring(
            "Cranky", "Enter CRANKY_KEY (vault master password):",
            show="*", parent=self.root,
        )
        if not key:
            return None
        self.cranky_key = key
        return key

    def on_toggle(self):
        if registry_has_var(ENV_VAR):
            self.turn_off()
        else:
            self.turn_on()

    def turn_on(self):
        self.status_msg.config(text="Unlocking Cranky...", fg=DARK)
        self.root.update_idletasks()

        cranky_key = self.ensure_cranky_key()
        if not cranky_key:
            self.status_msg.config(text="Cancelled.", fg="gray")
            return

        key_name = self.state.get("key_name", "anthropic_api_key_general")
        try:
            api_key = cranky_read(key_name, cranky_key)
        except Exception as e:
            messagebox.showerror(
                "Fallback",
                f"Could not read {key_name} from Cranky:\n\n{e}",
            )
            self.cranky_key = None
            self.status_msg.config(text="Cranky unlock failed.", fg=RED)
            return

        if not api_key:
            messagebox.showerror("Fallback", f"Empty value returned for {key_name}.")
            self.status_msg.config(text="Empty key from Cranky.", fg=RED)
            return

        try:
            registry_set_var(ENV_VAR, api_key)
            broadcast_env_change()
        except Exception as e:
            messagebox.showerror("Fallback", f"Failed to set registry env var:\n\n{e}")
            self.status_msg.config(text="Registry write failed.", fg=RED)
            return

        self.state["enabled"] = True
        self.state["last_toggled"] = datetime.now(timezone.utc).isoformat()
        self.state["last_toggled_by"] = "widget"
        write_state(self.state)

        self.refresh()
        self.status_msg.config(text="Fallback ON. Open a new Claude Code window.", fg=GREEN)

    def turn_off(self):
        try:
            registry_delete_var(ENV_VAR)
            broadcast_env_change()
        except Exception as e:
            messagebox.showerror("Fallback", f"Failed to clear registry env var:\n\n{e}")
            self.status_msg.config(text="Registry clear failed.", fg=RED)
            return

        self.state["enabled"] = False
        self.state["last_toggled"] = datetime.now(timezone.utc).isoformat()
        self.state["last_toggled_by"] = "widget"
        write_state(self.state)

        self.refresh()
        self.status_msg.config(text="Fallback OFF. Subscription billing restored.", fg=DARK)


def main():
    root = tk.Tk()
    FallbackWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
