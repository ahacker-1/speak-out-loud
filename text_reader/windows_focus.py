from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes


SW_RESTORE = 9


class ForegroundWindowTracker:
    def __init__(self, own_hwnd: int, own_process_id: int | None = None, user32=None, kernel32=None):
        self.own_hwnd = own_hwnd
        self.own_process_id = own_process_id if own_process_id is not None else os.getpid()
        self.last_external_hwnd = 0
        self._user32 = user32 or ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = kernel32 or ctypes.WinDLL("kernel32", use_last_error=True)
        if user32 is None or kernel32 is None:
            self._configure_api()

    def _configure_api(self) -> None:
        self._user32.GetForegroundWindow.restype = wintypes.HWND
        self._user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
        self._user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        self._user32.AttachThreadInput.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.BOOL,
        ]
        self._user32.IsWindow.argtypes = [wintypes.HWND]
        self._user32.IsIconic.argtypes = [wintypes.HWND]
        self._user32.IsIconic.restype = wintypes.BOOL
        self._user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        self._user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        self._kernel32.GetCurrentThreadId.restype = wintypes.DWORD

    def sample(self) -> None:
        hwnd = self._user32.GetForegroundWindow()
        if hwnd and hwnd != self.own_hwnd and not self._is_own_process_window(hwnd):
            self.last_external_hwnd = hwnd

    def focus_last_external(self, delay: float = 0.05) -> None:
        hwnd = self.last_external_hwnd
        if not hwnd or not self._user32.IsWindow(hwnd):
            return
        foreground = self._user32.GetForegroundWindow()
        foreground_thread = self._user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
        target_thread = self._user32.GetWindowThreadProcessId(hwnd, None)
        current_thread = self._kernel32.GetCurrentThreadId()
        if foreground_thread:
            self._user32.AttachThreadInput(current_thread, foreground_thread, True)
        self._user32.AttachThreadInput(current_thread, target_thread, True)
        try:
            if self._user32.IsIconic(hwnd):
                self._user32.ShowWindow(hwnd, SW_RESTORE)
            self._user32.SetForegroundWindow(hwnd)
        finally:
            self._user32.AttachThreadInput(current_thread, target_thread, False)
            if foreground_thread:
                self._user32.AttachThreadInput(current_thread, foreground_thread, False)
        if delay:
            time.sleep(delay)

    def _is_own_process_window(self, hwnd: int) -> bool:
        process_id = wintypes.DWORD()
        self._user32.GetWindowThreadProcessId(hwnd, ctypes.pointer(process_id))
        return process_id.value == self.own_process_id
