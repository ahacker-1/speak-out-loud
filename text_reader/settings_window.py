from __future__ import annotations

from pathlib import Path
from tkinter import BooleanVar, StringVar, Toplevel, ttk

from text_reader.settings_store import TTS_SPEEDS, TTS_VOICES, update_env_file
from text_reader.startup import is_startup_enabled, set_startup_enabled


class SettingsWindow:
    def __init__(self, root, config, on_saved=None, env_path: str | Path = ".env"):
        self.root = root
        self.config = config
        self.on_saved = on_saved or (lambda _message: None)
        self.env_path = Path(env_path)
        self.window = Toplevel(root)
        self.window.title("Speak Out Loud Settings")
        self.window.resizable(False, False)
        self.window.attributes("-topmost", True)

        self.voice_var = StringVar(value=config.voice)
        self.speed_var = StringVar(value=f"{config.speed:g}")
        self.hotkey_var = StringVar(value=config.hotkey)
        self.right_click_var = BooleanVar(value=config.right_click_menu)
        self.startup_var = BooleanVar(value=is_startup_enabled())

        self._build()

    def _build(self) -> None:
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Voice").grid(row=0, column=0, sticky="w")
        voice = ttk.Combobox(frame, textvariable=self.voice_var, values=TTS_VOICES, state="readonly", width=24)
        voice.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=(0, 8))

        ttk.Label(frame, text="Hotkey").grid(row=1, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.hotkey_var, width=27).grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(0, 8))

        ttk.Label(frame, text="Speed").grid(row=2, column=0, sticky="w")
        speed = ttk.Combobox(frame, textvariable=self.speed_var, values=TTS_SPEEDS, state="readonly", width=24)
        speed.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=(0, 8))

        ttk.Checkbutton(
            frame,
            text="Show right-click menu",
            variable=self.right_click_var,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(0, 6))

        ttk.Checkbutton(
            frame,
            text="Start with Windows",
            variable=self.startup_var,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 10))

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Cancel", command=self.window.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Save", command=self.save).pack(side="left")

    def save(self) -> None:
        update_env_file(
            self.env_path,
            {
                "OPENAI_TTS_VOICE": self.voice_var.get(),
                "OPENAI_TTS_SPEED": self.speed_var.get(),
                "TEXT_READER_HOTKEY": self.hotkey_var.get(),
                "TEXT_READER_RIGHT_CLICK_MENU": "1" if self.right_click_var.get() else "0",
            },
        )
        set_startup_enabled(self.startup_var.get(), workspace=Path.cwd())
        self.window.destroy()
        self.on_saved("Settings saved. Restart the app to apply voice, hotkey, and right-click changes.")
