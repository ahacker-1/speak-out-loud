from __future__ import annotations

import threading

from text_reader.config import load_config
from text_reader.tts_client import OpenAITtsClient


def main() -> None:
    config = load_config()
    if not config.api_key:
        raise SystemExit("OPENAI_API_KEY is not configured. Run set-api-key.cmd first.")

    client = OpenAITtsClient(config)
    total = 0
    for part in client.stream_speech("This is a short Speak Out Loud smoke test.", threading.Event()):
        total += len(part)
        if total > 4096:
            break

    if total <= 0:
        raise SystemExit("OpenAI smoke test returned no audio bytes.")
    print(f"OpenAI smoke test received {total} audio bytes.")


if __name__ == "__main__":
    main()
