from __future__ import annotations

import time
import uuid
import ctypes
from dataclasses import dataclass
from ctypes import wintypes


CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040


class Win32ClipboardSnapshot:
    def __init__(self, items: list[tuple[int, int]]):
        self.items = items

    def close(self, kernel32) -> None:
        for _clipboard_format, handle in self.items:
            kernel32.GlobalFree(handle)
        self.items = []


class Win32Clipboard:
    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.ole32 = ctypes.WinDLL("ole32", use_last_error=True)
        self._configure_api()

    def _configure_api(self) -> None:
        self.user32.OpenClipboard.argtypes = [wintypes.HWND]
        self.user32.OpenClipboard.restype = wintypes.BOOL
        self.user32.CloseClipboard.argtypes = []
        self.user32.CloseClipboard.restype = wintypes.BOOL
        self.user32.EmptyClipboard.argtypes = []
        self.user32.EmptyClipboard.restype = wintypes.BOOL
        self.user32.EnumClipboardFormats.argtypes = [wintypes.UINT]
        self.user32.EnumClipboardFormats.restype = wintypes.UINT
        self.user32.GetClipboardData.argtypes = [wintypes.UINT]
        self.user32.GetClipboardData.restype = wintypes.HANDLE
        self.user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        self.user32.SetClipboardData.restype = wintypes.HANDLE
        self.kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        self.kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        self.kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalLock.restype = ctypes.c_void_p
        self.kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalUnlock.restype = wintypes.BOOL
        self.kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalFree.restype = wintypes.HGLOBAL
        self.ole32.OleDuplicateData.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.UINT]
        self.ole32.OleDuplicateData.restype = wintypes.HANDLE

    def get_text(self) -> str:
        with self._opened():
            handle = self.user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ""
            locked = self.kernel32.GlobalLock(handle)
            if not locked:
                return ""
            try:
                return ctypes.wstring_at(locked)
            finally:
                self.kernel32.GlobalUnlock(handle)

    def set_text(self, text: str) -> None:
        data = (text + "\0").encode("utf-16-le")
        handle = self.kernel32.GlobalAlloc(GMEM_MOVEABLE | GMEM_ZEROINIT, len(data))
        if not handle:
            raise OSError(ctypes.get_last_error(), "GlobalAlloc failed for clipboard text")

        locked = self.kernel32.GlobalLock(handle)
        if not locked:
            self.kernel32.GlobalFree(handle)
            raise OSError(ctypes.get_last_error(), "GlobalLock failed for clipboard text")

        try:
            ctypes.memmove(locked, data, len(data))
        finally:
            self.kernel32.GlobalUnlock(handle)

        with self._opened():
            if not self.user32.EmptyClipboard():
                self.kernel32.GlobalFree(handle)
                raise OSError(ctypes.get_last_error(), "EmptyClipboard failed")
            if not self.user32.SetClipboardData(CF_UNICODETEXT, handle):
                self.kernel32.GlobalFree(handle)
                raise OSError(ctypes.get_last_error(), "SetClipboardData failed")

    def snapshot(self) -> Win32ClipboardSnapshot:
        items: list[tuple[int, int]] = []
        try:
            with self._opened():
                current_format = 0
                while True:
                    ctypes.set_last_error(0)
                    current_format = self.user32.EnumClipboardFormats(current_format)
                    if current_format == 0:
                        error = ctypes.get_last_error()
                        if error:
                            raise OSError(error, "EnumClipboardFormats failed")
                        break

                    handle = self.user32.GetClipboardData(current_format)
                    if not handle:
                        raise OSError(ctypes.get_last_error(), f"GetClipboardData failed for format {current_format}")
                    duplicate = self.ole32.OleDuplicateData(handle, current_format, GMEM_MOVEABLE)
                    if not duplicate:
                        raise OSError(
                            ctypes.get_last_error(),
                            f"Could not safely duplicate clipboard format {current_format}",
                        )
                    items.append((current_format, duplicate))
            return Win32ClipboardSnapshot(items)
        except Exception:
            Win32ClipboardSnapshot(items).close(self.kernel32)
            raise

    def restore(self, snapshot: Win32ClipboardSnapshot) -> None:
        with self._opened():
            if not self.user32.EmptyClipboard():
                raise OSError(ctypes.get_last_error(), "EmptyClipboard failed during restore")
            for index, (clipboard_format, handle) in enumerate(snapshot.items):
                if not self.user32.SetClipboardData(clipboard_format, handle):
                    for _remaining_format, remaining_handle in snapshot.items[index:]:
                        self.kernel32.GlobalFree(remaining_handle)
                    snapshot.items = []
                    raise OSError(
                        ctypes.get_last_error(),
                        f"SetClipboardData failed during restore for format {clipboard_format}",
                    )
            snapshot.items = []

    def _opened(self):
        return _OpenClipboard(self.user32)


class _OpenClipboard:
    def __init__(self, user32):
        self.user32 = user32

    def __enter__(self):
        for _ in range(20):
            if self.user32.OpenClipboard(None):
                return self
            time.sleep(0.025)
        raise OSError(ctypes.get_last_error(), "OpenClipboard failed")

    def __exit__(self, _exc_type, _exc, _tb):
        self.user32.CloseClipboard()


class PynputCopier:
    def __init__(self, focus_before_copy=None):
        self.focus_before_copy = focus_before_copy

    def copy_selection(self) -> None:
        try:
            from pynput.keyboard import Controller, Key
        except ImportError as exc:
            raise RuntimeError("pynput is required for global copy access. Run install.cmd first.") from exc

        if self.focus_before_copy:
            self.focus_before_copy()
            time.sleep(0.08)

        keyboard = Controller()
        with keyboard.pressed(Key.ctrl):
            keyboard.press("c")
            keyboard.release("c")


@dataclass
class SelectionReader:
    clipboard: object | None = None
    copier: object | None = None
    direct_reader: object | None = None
    timeout: float = 1.0
    poll_interval: float = 0.025

    def __post_init__(self) -> None:
        if self.clipboard is None:
            self.clipboard = Win32Clipboard()
        if self.copier is None:
            self.copier = PynputCopier()

    def read_selected_text(self) -> str:
        if self.direct_reader:
            try:
                direct_text = self.direct_reader.read_selected_text()
            except Exception:
                direct_text = ""
            if direct_text and direct_text.strip():
                return direct_text.strip()

        original = self.clipboard.snapshot()
        sentinel = f"__TEXT_READER_COPY_SENTINEL_{uuid.uuid4()}__"
        self.clipboard.set_text(sentinel)

        try:
            self.copier.copy_selection()
            deadline = time.monotonic() + self.timeout
            while time.monotonic() < deadline:
                copied = self.clipboard.get_text()
                if copied != sentinel:
                    return copied.strip()
                time.sleep(self.poll_interval)
            return ""
        finally:
            self.clipboard.restore(original)
