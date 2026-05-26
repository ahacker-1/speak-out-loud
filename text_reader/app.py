from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk

from text_reader.audio import SoundDeviceSpeaker
from text_reader.config import load_config
from text_reader.reader import TextReader
from text_reader.selection import PynputCopier, SelectionReader
from text_reader.tts_client import OpenAITtsClient
from text_reader.tray import TrayCallbacks, TrayController
from text_reader.uia_selection import UIAutomationSelectionReader
from text_reader.windows_focus import ForegroundWindowTracker


def build_selection_reader(config, focus_tracker) -> SelectionReader:
    return SelectionReader(
        copier=PynputCopier(focus_before_copy=focus_tracker.focus_last_external),
        direct_reader=UIAutomationSelectionReader(focus_before_read=focus_tracker.focus_last_external),
        timeout=config.copy_timeout,
    )


def build_tray_controller(command_queue: queue.Queue) -> TrayController:
    return TrayController(
        callbacks=TrayCallbacks(
            speak=lambda: command_queue.put("speak_selection"),
            play=lambda: command_queue.put("play"),
            pause=lambda: command_queue.put("pause"),
            stop=lambda: command_queue.put("stop"),
            show=lambda: command_queue.put("show_window"),
            settings=lambda: command_queue.put("settings"),
            quit=lambda: command_queue.put("quit_app"),
        )
    )


class TextReaderApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.config = load_config()
        self.status_queue: queue.Queue[str] = queue.Queue()
        self.command_queue: queue.Queue[str] = queue.Queue()
        self.focus_tracker = ForegroundWindowTracker(self.root.winfo_id())
        self.selection_reader = build_selection_reader(self.config, self.focus_tracker)
        self.reader = TextReader(
            tts_client=OpenAITtsClient(self.config),
            speaker=SoundDeviceSpeaker(self.config.sample_rate, self.config.channels),
            max_chars=self.config.max_chars,
            on_status=self.post_status,
        )
        self.hotkey_listener = None
        self.mouse_listener = None
        self.tray_controller = build_tray_controller(self.command_queue)

        self.root.title("Speak Out Loud")
        self.root.geometry("430x170")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.status_var = tk.StringVar(value=f"Ready - hotkey {self.config.hotkey}")
        self._build_ui()
        self._start_hotkey()
        self._start_mouse_menu()
        self._start_tray()
        self._sample_foreground()
        self._poll_status()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill="both", expand=True)

        title = ttk.Label(frame, text="Speak Out Loud", font=("Segoe UI", 14, "bold"))
        title.pack(anchor="w")

        status = ttk.Label(frame, textvariable=self.status_var, wraplength=400)
        status.pack(anchor="w", pady=(8, 10))

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")

        speak_button = ttk.Button(buttons, text="Speak Out Loud", command=self.speak_selection)
        speak_button.pack(side="left", fill="x", expand=True)

        play_button = ttk.Button(buttons, text="Play", command=self.play)
        play_button.pack(side="left", padx=(8, 0))

        pause_button = ttk.Button(buttons, text="Pause", command=self.pause)
        pause_button.pack(side="left", padx=(8, 0))

        stop_button = ttk.Button(buttons, text="Stop", command=self.stop)
        stop_button.pack(side="left", padx=(8, 0))

        settings_button = ttk.Button(buttons, text="Settings", command=self.open_settings)
        settings_button.pack(side="left", padx=(8, 0))

    def _start_hotkey(self) -> None:
        try:
            from pynput.keyboard import GlobalHotKeys
        except ImportError:
            self.post_status("Hotkey unavailable. Run install.cmd.")
            return

        self.hotkey_listener = GlobalHotKeys({self.config.hotkey: self._hotkey_callback})
        self.hotkey_listener.daemon = True
        self.hotkey_listener.start()

    def _start_mouse_menu(self) -> None:
        if not self.config.right_click_menu:
            return
        try:
            from pynput.mouse import Listener
        except ImportError:
            self.post_status("Right-click menu unavailable. Run install.cmd.")
            return

        self.mouse_listener = Listener(on_click=self._mouse_callback)
        self.mouse_listener.daemon = True
        self.mouse_listener.start()

    def _start_tray(self) -> None:
        if not self.tray_controller.start():
            self.post_status("Tray unavailable. Run install.cmd.")

    def _hotkey_callback(self) -> None:
        self.focus_tracker.sample()
        self.command_queue.put("speak_selection")

    def _mouse_callback(self, x, y, button, pressed) -> None:
        if pressed or not self._is_right_mouse_button(button):
            return
        self.focus_tracker.sample()
        self.command_queue.put(("show_context_menu", int(x), int(y)))

    @staticmethod
    def _is_right_mouse_button(button) -> bool:
        return getattr(button, "name", "") == "right" or str(button).lower().endswith(".right")

    def _sample_foreground(self) -> None:
        self.focus_tracker.sample()
        self.root.after(150, self._sample_foreground)

    def speak_selection(self) -> None:
        threading.Thread(target=self._speak_selection_worker, daemon=True).start()

    def _speak_selection_worker(self) -> None:
        self.post_status("Copying selected text...")
        try:
            text = self.selection_reader.read_selected_text()
            if not text:
                self.post_status("No selected text found")
                return
            self.reader.speak(text)
        except Exception as exc:
            self.post_status(f"Error: {exc}")
        finally:
            self.command_queue.put("raise_app")

    def play(self) -> None:
        self.reader.resume()

    def pause(self) -> None:
        self.reader.pause()

    def stop(self) -> None:
        self.reader.stop()
        self.post_status("Stopping...")

    def post_status(self, message: str) -> None:
        self.status_queue.put(message)

    def _poll_status(self) -> None:
        while True:
            try:
                command = self.command_queue.get_nowait()
            except queue.Empty:
                break
            if command == "speak_selection":
                self.speak_selection()
            elif command == "raise_app":
                self._raise_app()
            elif command == "play":
                self.play()
            elif command == "pause":
                self.pause()
            elif command == "stop":
                self.stop()
            elif command == "show_window":
                self._raise_app()
            elif command == "settings":
                self.open_settings()
            elif command == "quit_app":
                self.close()
            elif (
                isinstance(command, tuple)
                and len(command) == 3
                and command[0] == "show_context_menu"
            ):
                self._show_context_menu(command[1], command[2])

        while True:
            try:
                self.status_var.set(self.status_queue.get_nowait())
            except queue.Empty:
                break
        self.root.after(100, self._poll_status)

    def _raise_app(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.root.attributes("-topmost", True)

    def _show_context_menu(self, x: int, y: int) -> None:
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Speak Out Loud", command=self.speak_selection)
        menu.add_separator()
        menu.add_command(label="Play", command=self.play)
        menu.add_command(label="Pause", command=self.pause)
        menu.add_command(label="Stop", command=self.stop)
        menu.add_separator()
        menu.add_command(label="Settings", command=self.open_settings)
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def open_settings(self) -> None:
        from text_reader.settings_window import SettingsWindow

        SettingsWindow(self.root, self.config, on_saved=self.post_status)

    def close(self) -> None:
        self.reader.stop()
        if self.hotkey_listener:
            self.hotkey_listener.stop()
        if self.mouse_listener:
            self.mouse_listener.stop()
        self.tray_controller.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    app = TextReaderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
