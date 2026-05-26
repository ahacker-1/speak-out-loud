from __future__ import annotations

import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

from text_reader.selection import PynputCopier, SelectionReader, Win32Clipboard


TITLE = "TextReaderSelectionSmokeUnique"
EXPECTED_TEXT = "Cross process selected text"
CHILD_TEXT = f"{EXPECTED_TEXT} smoke"


class SelectionSmoke:
    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.enum_windows_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self._configure_api()

    def _configure_api(self) -> None:
        self.user32.EnumWindows.argtypes = [self.enum_windows_proc, wintypes.LPARAM]
        self.user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        self.user32.GetWindowTextLengthW.restype = ctypes.c_int
        self.user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user32.GetWindowTextW.restype = ctypes.c_int
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        self.user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self.user32.IsWindowVisible.restype = wintypes.BOOL
        self.user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
        self.kernel32.GetCurrentThreadId.restype = wintypes.DWORD

    def run(self) -> None:
        process = subprocess.Popen(
            [sys.executable, "-u", "-c", _child_code()],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ready = process.stdout.readline().strip() if process.stdout else ""
            if ready != "ready":
                raise RuntimeError(f"Child GUI did not become ready: {ready!r}")
            hwnd = self._wait_for_window(TITLE)
            selected = SelectionReader(
                clipboard=Win32Clipboard(),
                copier=PynputCopier(focus_before_copy=lambda: self._focus_window(hwnd)),
                timeout=1.0,
                poll_interval=0.01,
            ).read_selected_text()
            if selected != EXPECTED_TEXT:
                raise RuntimeError(f"Expected {EXPECTED_TEXT!r}, got {selected!r}")
        finally:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()

    def _wait_for_window(self, title: str) -> int:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            hwnd = self._find_window_by_title(title)
            if hwnd:
                return hwnd
            time.sleep(0.1)
        raise RuntimeError(f"Could not find child GUI window {title!r}")

    def _find_window_by_title(self, title: str) -> int:
        found: list[int] = []

        def callback(hwnd, _lparam):
            if self.user32.IsWindowVisible(hwnd):
                length = self.user32.GetWindowTextLengthW(hwnd)
                if length:
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    self.user32.GetWindowTextW(hwnd, buffer, length + 1)
                    if buffer.value == title:
                        found.append(hwnd)
                        return False
            return True

        self.user32.EnumWindows(self.enum_windows_proc(callback), 0)
        return found[0] if found else 0

    def _focus_window(self, hwnd: int) -> None:
        foreground = self.user32.GetForegroundWindow()
        foreground_thread = self.user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
        target_thread = self.user32.GetWindowThreadProcessId(hwnd, None)
        current_thread = self.kernel32.GetCurrentThreadId()
        if foreground_thread:
            self.user32.AttachThreadInput(current_thread, foreground_thread, True)
        self.user32.AttachThreadInput(current_thread, target_thread, True)
        try:
            self.user32.ShowWindow(hwnd, 9)
            self.user32.SetForegroundWindow(hwnd)
        finally:
            self.user32.AttachThreadInput(current_thread, target_thread, False)
            if foreground_thread:
                self.user32.AttachThreadInput(current_thread, foreground_thread, False)
        time.sleep(0.3)


def _child_code() -> str:
    return f"""
import tkinter as tk
root = tk.Tk()
root.title({TITLE!r})
root.geometry("420x180+120+120")
text = tk.Text(root)
text.pack(fill="both", expand=True)
text.insert("1.0", {CHILD_TEXT!r})
text.tag_add(tk.SEL, "1.0", "1.{len(EXPECTED_TEXT)}")
text.mark_set(tk.INSERT, "1.{len(EXPECTED_TEXT)}")
text.focus_force()
root.update()
print("ready", flush=True)
root.mainloop()
"""


def main() -> None:
    SelectionSmoke().run()
    print("Cross-process selection smoke ok.")


if __name__ == "__main__":
    main()
