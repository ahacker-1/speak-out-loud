# Speak Out Loud v0.1.0

Initial open-source release.

## Highlights

- Read selected text aloud from Windows applications using OpenAI text-to-speech.
- Use UI Automation when available, with clipboard copy as a fallback.
- Preserve rich clipboard contents during fallback selection reads.
- Control playback from the app window, tray menu, hotkey, or optional right-click popup.
- Configure voice, speed, hotkey, right-click menu, and startup behavior from Settings.

## Install

```cmd
install.cmd
set-api-key.cmd
start.cmd
```

## Verify

```cmd
test.cmd
```

Live smoke scripts are included for clipboard, selection, OpenAI TTS, and audio playback.

## License

Apache-2.0
