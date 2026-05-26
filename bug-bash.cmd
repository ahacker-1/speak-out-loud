@echo off
setlocal
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo [1/8] Dependency check
"%PY%" -m pip check || exit /b 1

echo [2/8] Unit and regression scenarios
"%PY%" -m unittest discover -s tests -v || exit /b 1

echo [3/8] Compile check
"%PY%" -m compileall text_reader tests || exit /b 1

echo [4/8] Clipboard multi-format restore smoke
call smoke-clipboard.cmd || exit /b 1

echo [5/8] Cross-process selection smoke
call smoke-selection.cmd || exit /b 1

echo [6/8] OpenAI TTS API smoke
call smoke-openai.cmd || exit /b 1

echo [7/8] Live audio playback smoke
call smoke-audio.cmd || exit /b 1

echo [8/8] UI startup smoke
"%PY%" -c "import tkinter as tk; from text_reader.app import TextReaderApp; root = tk.Tk(); root.withdraw(); app = TextReaderApp(root); root.after(500, app.close); root.mainloop(); print('UI startup smoke ok.')" || exit /b 1

echo.
echo Bug bash passed.
