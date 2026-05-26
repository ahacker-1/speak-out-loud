from __future__ import annotations

import ctypes
import os
import threading
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass


Callback = Callable[[], None]
HCURSOR = getattr(wintypes, "HCURSOR", wintypes.HANDLE)
HBRUSH = getattr(wintypes, "HBRUSH", wintypes.HANDLE)
UINT_PTR = getattr(wintypes, "UINT_PTR", wintypes.WPARAM)
LRESULT = getattr(wintypes, "LRESULT", wintypes.LPARAM)


@dataclass
class TrayCallbacks:
    speak: Callback | None = None
    play: Callback | None = None
    pause: Callback | None = None
    stop: Callback | None = None
    show: Callback | None = None
    settings: Callback | None = None
    quit: Callback | None = None


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", POINT),
    ]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", ctypes.c_void_p),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", HCURSOR),
        ("hbrBackground", HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class TrayController:
    WM_COMMAND = 0x0111
    WM_CLOSE = 0x0010
    WM_DESTROY = 0x0002
    WM_RBUTTONUP = 0x0205
    WM_LBUTTONDBLCLK = 0x0203
    WM_TRAYICON = 0x8000 + 20

    NIM_ADD = 0
    NIM_DELETE = 2
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004

    MF_STRING = 0x0000
    MF_SEPARATOR = 0x0800
    TPM_RIGHTBUTTON = 0x0002
    IDI_APPLICATION = 32512

    ID_SPEAK = 1001
    ID_PLAY = 1002
    ID_PAUSE = 1003
    ID_STOP = 1004
    ID_SHOW = 1005
    ID_SETTINGS = 1006
    ID_QUIT = 1007

    MENU_ITEMS = (
        (ID_SPEAK, "Speak Out Loud"),
        (ID_PLAY, "Play"),
        (ID_PAUSE, "Pause"),
        (ID_STOP, "Stop"),
        (0, ""),
        (ID_SHOW, "Show Window"),
        (ID_SETTINGS, "Settings"),
        (ID_QUIT, "Quit"),
    )

    def __init__(self, callbacks: TrayCallbacks):
        self.callbacks = callbacks
        self.hwnd = None
        self.thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._wnd_proc = None
        self._class_name = f"SpeakOutLoudTray_{os.getpid()}"
        self._user32 = None
        self._shell32 = None
        self.error: Exception | None = None

    def start(self) -> bool:
        if os.name != "nt":
            return False
        if self.thread and self.thread.is_alive():
            return True

        self.thread = threading.Thread(target=self._run, name="TextReaderTray", daemon=True)
        self.thread.start()
        return self._ready.wait(timeout=2) and self.error is None and bool(self.hwnd)

    def stop(self) -> None:
        if self.hwnd and self._user32:
            self._user32.PostMessageW(self.hwnd, self.WM_CLOSE, 0, 0)

    def _run(self) -> None:
        try:
            self.error = None
            self._initialize_apis()
            self._create_window()
            self._add_icon()
            self._ready.set()
            self._message_loop()
        except Exception as exc:
            self.error = exc
            self._ready.set()

    def _initialize_apis(self) -> None:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        self._user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        self._user32.RegisterClassW.restype = wintypes.ATOM
        self._user32.CreateWindowExW.argtypes = [
            wintypes.DWORD,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HWND,
            wintypes.HMENU,
            wintypes.HINSTANCE,
            wintypes.LPVOID,
        ]
        self._user32.CreateWindowExW.restype = wintypes.HWND
        self._user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self._user32.DefWindowProcW.restype = LRESULT
        self._user32.DestroyWindow.argtypes = [wintypes.HWND]
        self._user32.PostQuitMessage.argtypes = [ctypes.c_int]
        self._user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        self._user32.GetMessageW.restype = wintypes.BOOL
        self._user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
        self._user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
        self._user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
        self._user32.LoadIconW.restype = wintypes.HICON
        self._user32.CreatePopupMenu.restype = wintypes.HMENU
        self._user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, UINT_PTR, wintypes.LPCWSTR]
        self._user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
        self._user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        self._user32.TrackPopupMenu.argtypes = [
            wintypes.HMENU,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HWND,
            ctypes.c_void_p,
        ]
        self._user32.DestroyMenu.argtypes = [wintypes.HMENU]
        self._user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self._shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
        self._shell32.Shell_NotifyIconW.restype = wintypes.BOOL
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE
        self._hinstance = kernel32.GetModuleHandleW(None)

    def _create_window(self) -> None:
        self._wnd_proc = WNDPROC(self._window_proc)
        window_class = WNDCLASSW()
        window_class.lpfnWndProc = ctypes.cast(self._wnd_proc, ctypes.c_void_p).value
        window_class.hInstance = self._hinstance
        window_class.lpszClassName = self._class_name
        self._user32.RegisterClassW(ctypes.byref(window_class))
        self.hwnd = self._user32.CreateWindowExW(
            0,
            self._class_name,
            "Speak Out Loud Tray",
            0,
            0,
            0,
            0,
            0,
            None,
            None,
            self._hinstance,
            None,
        )
        if not self.hwnd:
            raise OSError(ctypes.get_last_error(), "CreateWindowExW failed for tray")

    def _add_icon(self) -> None:
        data = self._notify_data()
        if not self._shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(data)):
            raise OSError(ctypes.get_last_error(), "Shell_NotifyIconW failed while adding tray icon")

    def _delete_icon(self) -> None:
        if self.hwnd and self._shell32:
            data = self._notify_data()
            self._shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(data))

    def _notify_data(self) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self.hwnd
        data.uID = 1
        data.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
        data.uCallbackMessage = self.WM_TRAYICON
        data.hIcon = self._user32.LoadIconW(None, self.IDI_APPLICATION)
        data.szTip = "Speak Out Loud"
        return data

    def _message_loop(self) -> None:
        message = MSG()
        while self._user32.GetMessageW(ctypes.byref(message), None, 0, 0) != 0:
            self._user32.TranslateMessage(ctypes.byref(message))
            self._user32.DispatchMessageW(ctypes.byref(message))

    def _window_proc(self, hwnd, message, wparam, lparam):
        if message == self.WM_TRAYICON:
            if lparam == self.WM_RBUTTONUP:
                self._show_menu(hwnd)
                return 0
            if lparam == self.WM_LBUTTONDBLCLK:
                self._dispatch_command(self.ID_SHOW)
                return 0
        if message == self.WM_COMMAND:
            self._dispatch_command(wparam & 0xFFFF)
            return 0
        if message == self.WM_CLOSE:
            self._delete_icon()
            self._user32.DestroyWindow(hwnd)
            self.hwnd = None
            return 0
        if message == self.WM_DESTROY:
            self._user32.PostQuitMessage(0)
            return 0
        return self._user32.DefWindowProcW(hwnd, message, wparam, lparam)

    def _show_menu(self, hwnd) -> None:
        menu = self._user32.CreatePopupMenu()
        try:
            for command_id, label in self.MENU_ITEMS:
                if command_id:
                    self._user32.AppendMenuW(menu, self.MF_STRING, command_id, label)
                else:
                    self._user32.AppendMenuW(menu, self.MF_SEPARATOR, 0, None)
            point = POINT()
            self._user32.GetCursorPos(ctypes.byref(point))
            self._user32.SetForegroundWindow(hwnd)
            self._user32.TrackPopupMenu(menu, self.TPM_RIGHTBUTTON, point.x, point.y, 0, hwnd, None)
        finally:
            self._user32.DestroyMenu(menu)

    def _dispatch_command(self, command_id: int) -> None:
        callbacks = {
            self.ID_SPEAK: self.callbacks.speak,
            self.ID_PLAY: self.callbacks.play,
            self.ID_PAUSE: self.callbacks.pause,
            self.ID_STOP: self.callbacks.stop,
            self.ID_SHOW: self.callbacks.show,
            self.ID_SETTINGS: self.callbacks.settings,
            self.ID_QUIT: self.callbacks.quit,
        }
        callback = callbacks.get(command_id)
        if callback:
            callback()
