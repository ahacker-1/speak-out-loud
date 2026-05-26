from __future__ import annotations

import threading

from text_reader.audio import SoundDeviceSpeaker
from text_reader.config import load_config
from text_reader.tts_client import OpenAITtsClient


def main() -> None:
    config = load_config()
    if not config.api_key:
        raise SystemExit("OPENAI_API_KEY is not configured. Add it to .env or run set-api-key.cmd.")

    stop_event = threading.Event()
    client = OpenAITtsClient(config)
    speaker = SoundDeviceSpeaker(config.sample_rate, config.channels)
    speaker.play(
        client.stream_speech("Speak Out Loud live playback bug bash scenario.", stop_event),
        stop_event,
    )
    print("Live audio playback smoke ok.")


if __name__ == "__main__":
    main()
