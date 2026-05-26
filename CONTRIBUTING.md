# Contributing

Thanks for helping improve Speak Out Loud.

## Local Setup

This project is Windows-first. Use Command Prompt or PowerShell and the checked-in `.cmd` scripts.

```cmd
install.cmd
test.cmd
```

For live OpenAI TTS smoke tests, configure an API key locally:

```cmd
set-api-key.cmd
```

Do not commit `.env`, API keys, generated virtual environments, cache folders, or build artifacts.

## Development Guidelines

- Keep the app usable from the Windows `.cmd` entry points.
- Keep global keyboard, mouse, tray, and Tkinter work thread-safe.
- Preserve clipboard contents when touching selection logic.
- Avoid logging or printing API keys, selected text, or generated audio payloads.
- Add or update tests for behavior changes.

## Verification

Run the standard test suite before opening a pull request:

```cmd
test.cmd
```

For changes touching clipboard, UI Automation, audio playback, or OpenAI requests, run the relevant smoke scripts too:

```cmd
smoke-clipboard.cmd
smoke-selection.cmd
smoke-openai.cmd
smoke-audio.cmd
```

`bug-bash.cmd` runs the full local scenario suite, including live tests that require an API key and foreground-window access.

## License

By contributing, you agree that your contributions are licensed under the Apache License, Version 2.0.
