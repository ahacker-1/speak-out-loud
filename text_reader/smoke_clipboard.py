from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from text_reader.selection import SelectionReader, Win32Clipboard


CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040
CUSTOM_PAYLOAD = b"text-reader-custom-format-payload"


class ClipboardSmoke:
    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._configure_api()
        self.custom_format = self.user32.RegisterClipboardFormatW("TextReaderProductionSmoke")
        if not self.custom_format:
            raise OSError(ctypes.get_last_error(), "RegisterClipboardFormatW failed")

    def _configure_api(self) -> None:
        self.user32.OpenClipboard.argtypes = [wintypes.HWND]
        self.user32.OpenClipboard.restype = wintypes.BOOL
        self.user32.CloseClipboard.argtypes = []
        self.user32.CloseClipboard.restype = wintypes.BOOL
        self.user32.EmptyClipboard.argtypes = []
        self.user32.EmptyClipboard.restype = wintypes.BOOL
        self.user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        self.user32.SetClipboardData.restype = wintypes.HANDLE
        self.user32.GetClipboardData.argtypes = [wintypes.UINT]
        self.user32.GetClipboardData.restype = wintypes.HANDLE
        self.user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
        self.user32.RegisterClipboardFormatW.restype = wintypes.UINT
        self.kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        self.kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        self.kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalLock.restype = ctypes.c_void_p
        self.kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalUnlock.restype = wintypes.BOOL
        self.kernel32.GlobalSize.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalSize.restype = ctypes.c_size_t
        self.kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalFree.restype = wintypes.HGLOBAL

    def run(self) -> None:
        clipboard = Win32Clipboard()
        original = clipboard.snapshot()
        try:
            self._set_clipboard_with_custom_format()
            selected = SelectionReader(
                clipboard=Win32Clipboard(),
                copier=_CopySelection(),
                timeout=0.5,
                poll_interval=0.001,
            ).read_selected_text()
            restored_text = Win32Clipboard().get_text()
            restored_custom = self._read_custom_payload()

            if selected != "selected smoke text":
                raise RuntimeError(f"Expected selected text, got {selected!r}")
            if restored_text != "text before":
                raise RuntimeError(f"Expected restored text, got {restored_text!r}")
            if restored_custom[: len(CUSTOM_PAYLOAD)] != CUSTOM_PAYLOAD:
                raise RuntimeError("Custom clipboard format was not restored")
        finally:
            clipboard.restore(original)

    def _open_clipboard(self) -> None:
        for _ in range(20):
            if self.user32.OpenClipboard(None):
                return
            time.sleep(0.025)
        raise OSError(ctypes.get_last_error(), "OpenClipboard failed")

    def _alloc_bytes(self, data: bytes) -> int:
        handle = self.kernel32.GlobalAlloc(GMEM_MOVEABLE | GMEM_ZEROINIT, len(data))
        if not handle:
            raise OSError(ctypes.get_last_error(), "GlobalAlloc failed")
        locked = self.kernel32.GlobalLock(handle)
        if not locked:
            self.kernel32.GlobalFree(handle)
            raise OSError(ctypes.get_last_error(), "GlobalLock failed")
        try:
            ctypes.memmove(locked, data, len(data))
        finally:
            self.kernel32.GlobalUnlock(handle)
        return handle

    def _set_clipboard_with_custom_format(self) -> None:
        text_handle = self._alloc_bytes(("text before" + "\0").encode("utf-16-le"))
        custom_handle = self._alloc_bytes(CUSTOM_PAYLOAD)
        self._open_clipboard()
        try:
            if not self.user32.EmptyClipboard():
                raise OSError(ctypes.get_last_error(), "EmptyClipboard failed")
            if not self.user32.SetClipboardData(CF_UNICODETEXT, text_handle):
                raise OSError(ctypes.get_last_error(), "SetClipboardData text failed")
            text_handle = 0
            if not self.user32.SetClipboardData(self.custom_format, custom_handle):
                raise OSError(ctypes.get_last_error(), "SetClipboardData custom failed")
            custom_handle = 0
        finally:
            self.user32.CloseClipboard()
            if text_handle:
                self.kernel32.GlobalFree(text_handle)
            if custom_handle:
                self.kernel32.GlobalFree(custom_handle)

    def _read_custom_payload(self) -> bytes:
        self._open_clipboard()
        try:
            handle = self.user32.GetClipboardData(self.custom_format)
            if not handle:
                return b""
            locked = self.kernel32.GlobalLock(handle)
            if not locked:
                return b""
            try:
                size = self.kernel32.GlobalSize(handle)
                return ctypes.string_at(locked, size)
            finally:
                self.kernel32.GlobalUnlock(handle)
        finally:
            self.user32.CloseClipboard()


class _CopySelection:
    def copy_selection(self) -> None:
        Win32Clipboard().set_text("selected smoke text")


def main() -> None:
    ClipboardSmoke().run()
    print("Clipboard multi-format restore smoke ok.")


if __name__ == "__main__":
    main()
