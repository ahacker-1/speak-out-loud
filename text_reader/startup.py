from __future__ import annotations

import os
from pathlib import Path


SHORTCUT_NAME = "Speak Out Loud.lnk"


def startup_shortcut_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / SHORTCUT_NAME
    return Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / SHORTCUT_NAME


def is_startup_enabled(shortcut_path: str | Path | None = None) -> bool:
    return Path(shortcut_path or startup_shortcut_path()).exists()


def set_startup_enabled(
    enabled: bool,
    workspace: str | Path | None = None,
    shortcut_path: str | Path | None = None,
    shortcut_writer=None,
) -> None:
    path = Path(shortcut_path or startup_shortcut_path())
    if enabled:
        if workspace is None:
            workspace = Path.cwd()
        writer = shortcut_writer or create_startup_shortcut
        writer(path, Path(workspace))
        return

    if path.exists():
        path.unlink()


def create_startup_shortcut(shortcut_path: Path, workspace: Path) -> None:
    shortcut_path.parent.mkdir(parents=True, exist_ok=True)
    target = workspace / ".venv" / "Scripts" / "pythonw.exe"
    target_path = str(target if target.exists() else "pythonw.exe")

    shell = _wscript_shell()
    shortcut = shell.CreateShortcut(str(shortcut_path))
    shortcut.TargetPath = target_path
    shortcut.Arguments = "-m text_reader"
    shortcut.WorkingDirectory = str(workspace)
    shortcut.Description = "Launch Speak Out Loud text reader"
    icon = Path("C:/Windows/System32/SndVol.exe")
    if icon.exists():
        shortcut.IconLocation = f"{icon},0"
    shortcut.Save()


def _wscript_shell():
    try:
        import win32com.client

        return win32com.client.Dispatch("WScript.Shell")
    except ImportError:
        import comtypes.client

        return comtypes.client.CreateObject("WScript.Shell", dynamic=True)
