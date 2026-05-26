# Speak Out Loud

Speak Out Loud is a small Windows utility for reading selected text aloud from any application with OpenAI text-to-speech.

It is built for people who want a simple local reading helper: highlight text, trigger the app, and hear the selection spoken back with controllable playback.

## Features

- Reads selected text from Windows applications.
- Uses Windows UI Automation first, then falls back to clipboard copy.
- Restores the full Windows clipboard after fallback copy, including non-text formats.
- Streams OpenAI TTS audio in chunks for long selections.
- Supports play, pause, stop, tray controls, global hotkey, and an optional right-click popup.
- Includes a settings window for voice, speed, hotkey, right-click menu, and startup behavior.
- Keeps API keys out of Git with `.env` and Windows user environment support.

## Requirements

- Windows 10 or Windows 11
- Python 3.10+
- An OpenAI API key

This project is Windows-first. Use Command Prompt or PowerShell and the checked-in `.cmd` scripts. The global hotkey, mouse listener, clipboard, startup shortcut, tray, and UI Automation paths depend on Windows APIs.

## Setup

```cmd
install.cmd
set-api-key.cmd
start.cmd
```

`set-api-key.cmd` saves your OpenAI API key to your Windows user environment. You can also create a local `.env` file from `.env.example`.

For a visible debug console, run:

```cmd
run.cmd
```

## Use

1. Highlight text in any app.
2. Right-click and choose `Speak Out Loud`, use the tray icon, click the always-on-top button, or press `Ctrl+Alt+S`.
3. Use `Play`, `Pause`, or `Stop` to control playback.
4. Open `Settings` to change the voice, playback speed, hotkey, right-click menu, or Windows startup behavior.

The app first tries Windows UI Automation to read selected text directly. If that is unavailable, it uses a temporary clipboard copy and restores the original clipboard afterward.

## Privacy And API Keys

When you ask the app to speak selected text, that selected text is sent to OpenAI's text-to-speech API.

Your OpenAI API key should stay local:

- `.env` is ignored by Git.
- `.env.example` is safe to publish.
- Windows user environment variables also work.
- Errors are written so API keys are not included in exception messages.

The default API endpoint is OpenAI's speech endpoint. `OPENAI_TTS_ENDPOINT` is ignored unless you explicitly set `TEXT_READER_ALLOW_UNSAFE_ENDPOINT=1`.

## Configuration

Optional environment variables:

```text
OPENAI_API_KEY=...
OPENAI_TTS_MODEL=gpt-4o-mini-tts
OPENAI_TTS_VOICE=marin
OPENAI_TTS_SPEED=1.25
TEXT_READER_HOTKEY=<ctrl>+<alt>+s
TEXT_READER_RIGHT_CLICK_MENU=1
TEXT_READER_MAX_CHARS=2400
```

`OPENAI_TTS_SPEED` is clamped to OpenAI's supported `0.25` to `4.0` range.

## Tests

Run the unit and regression suite:

```cmd
test.cmd
```

Live smoke tests:

```cmd
smoke-openai.cmd
smoke-clipboard.cmd
smoke-selection.cmd
smoke-audio.cmd
```

Run `bug-bash.cmd` for the full scenario suite. It includes live tests that require an OpenAI API key, foreground-window access, and local audio playback.

## Development

Install dependencies:

```cmd
install.cmd
```

Run tests:

```cmd
test.cmd
```

The package also exposes a console script when installed in editable/package form:

```cmd
speak-out-loud
```

## Project Notes

- Runtime dependencies are intentionally small.
- The tray icon uses native Windows APIs through `ctypes`, not a separate tray/image framework.
- The global hotkey and right-click listener queue work onto the Tk UI loop before touching UI state.
- Windows UI Automation is tried before clipboard copy to reduce focus flicker and clipboard churn.
- Clipboard capture uses Win32 multi-format snapshot and restore.

## License

Apache License, Version 2.0. See [LICENSE](LICENSE).
