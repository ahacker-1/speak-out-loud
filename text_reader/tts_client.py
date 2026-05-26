from __future__ import annotations

import threading
import time
from collections.abc import Iterator

import httpx

from text_reader.config import AppConfig


class OpenAITtsClient:
    def __init__(self, config: AppConfig, http_client: httpx.Client | None = None):
        self.config = config
        self.http_client = http_client or httpx.Client(timeout=config.request_timeout)

    def stream_speech(self, text: str, stop_event: threading.Event | None = None) -> Iterator[bytes]:
        if not self.config.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured. Run set-api-key.cmd, then run.cmd.")

        payload = {
            "model": self.config.model,
            "voice": self.config.voice,
            "speed": self.config.speed,
            "input": text,
            "response_format": self.config.response_format,
        }
        if self.config.instructions:
            payload["instructions"] = self.config.instructions

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        for attempt in range(3):
            if stop_event and stop_event.is_set():
                return
            try:
                with self.http_client.stream(
                    "POST",
                    self.config.endpoint,
                    headers=headers,
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    for chunk in response.iter_bytes():
                        if stop_event and stop_event.is_set():
                            return
                        if chunk:
                            yield chunk
                    return
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status not in {408, 409, 429, 500, 502, 503, 504} or attempt == 2:
                    detail = exc.response.text[:500]
                    raise RuntimeError(f"OpenAI TTS request failed ({status}): {detail}") from exc
            except httpx.HTTPError as exc:
                if attempt == 2:
                    raise RuntimeError(f"OpenAI TTS request failed: {exc}") from exc
            time.sleep(0.75 * (attempt + 1))
