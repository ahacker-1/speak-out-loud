# Security Policy

## Supported Versions

Security fixes are accepted for the current `main` branch.

## Reporting a Vulnerability

Please report security issues privately by emailing `info@theaiconsultingnetwork.com`.

Do not open a public issue for a vulnerability that could expose user secrets, selected text, generated audio, or local system details.

## Security Notes

- Real OpenAI API keys belong in `.env` or the Windows user environment, never in Git.
- `.env` is ignored by Git. `.env.example` is the only environment template intended for publication.
- The app sends selected text to OpenAI's text-to-speech API when speech is requested.
- The default API endpoint is locked to OpenAI. Custom endpoint overrides are ignored unless explicitly allowed with `TEXT_READER_ALLOW_UNSAFE_ENDPOINT=1`.
- The clipboard fallback snapshots and restores the Windows clipboard, including non-text formats.
