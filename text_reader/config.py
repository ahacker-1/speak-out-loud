from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


DEFAULT_ENDPOINT = "https://api.openai.com/v1/audio/speech"
MIN_TTS_SPEED = 0.25
MAX_TTS_SPEED = 4.0


@dataclass(frozen=True)
class AppConfig:
    api_key: str = ""
    model: str = "gpt-4o-mini-tts"
    voice: str = "marin"
    speed: float = 1.25
    response_format: str = "pcm"
    endpoint: str = DEFAULT_ENDPOINT
    instructions: str = "Speak clearly and naturally, preserving the meaning and flow of the selected text."
    max_chars: int = 1200
    sample_rate: int = 24000
    channels: int = 1
    hotkey: str = "<ctrl>+<alt>+s"
    right_click_menu: bool = True
    copy_timeout: float = 1.0
    request_timeout: float = 120.0

    @property
    def masked_key(self) -> str:
        if not self.api_key:
            return "not configured"
        if len(self.api_key) <= 8:
            return "configured"
        return f"{self.api_key[:3]}...{self.api_key[-4:]}"


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values


def _get_int(values: dict[str, str], key: str, default: int) -> int:
    value = values.get(key)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _get_float(values: dict[str, str], key: str, default: float) -> float:
    value = values.get(key)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _get_float_range(
    values: dict[str, str],
    key: str,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    value = _get_float(values, key, default)
    return min(max(value, minimum), maximum)


def _get_bool(values: dict[str, str], key: str, default: bool) -> bool:
    value = values.get(key)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _get_endpoint(values: dict[str, str]) -> str:
    endpoint = values.get("OPENAI_TTS_ENDPOINT", DEFAULT_ENDPOINT)
    if endpoint == DEFAULT_ENDPOINT:
        return endpoint

    allow_unsafe = values.get("TEXT_READER_ALLOW_UNSAFE_ENDPOINT", "").lower() in {"1", "true", "yes"}
    parsed = urlparse(endpoint)
    if allow_unsafe and parsed.scheme in {"http", "https"}:
        return endpoint
    return DEFAULT_ENDPOINT


def load_config(env_file: str | Path | None = ".env") -> AppConfig:
    values: dict[str, str] = {}
    if env_file is not None:
        values.update(_read_env_file(Path(env_file)))
    values.update({key: value for key, value in os.environ.items() if value is not None})

    return AppConfig(
        api_key=values.get("OPENAI_API_KEY", ""),
        model=values.get("OPENAI_TTS_MODEL", AppConfig.model),
        voice=values.get("OPENAI_TTS_VOICE", AppConfig.voice),
        speed=_get_float_range(
            values,
            "OPENAI_TTS_SPEED",
            AppConfig.speed,
            MIN_TTS_SPEED,
            MAX_TTS_SPEED,
        ),
        response_format=values.get("OPENAI_TTS_RESPONSE_FORMAT", AppConfig.response_format),
        endpoint=_get_endpoint(values),
        instructions=values.get("OPENAI_TTS_INSTRUCTIONS", AppConfig.instructions),
        max_chars=_get_int(values, "TEXT_READER_MAX_CHARS", AppConfig.max_chars),
        sample_rate=_get_int(values, "TEXT_READER_SAMPLE_RATE", AppConfig.sample_rate),
        channels=_get_int(values, "TEXT_READER_CHANNELS", AppConfig.channels),
        hotkey=values.get("TEXT_READER_HOTKEY", AppConfig.hotkey),
        right_click_menu=_get_bool(
            values,
            "TEXT_READER_RIGHT_CLICK_MENU",
            AppConfig.right_click_menu,
        ),
        copy_timeout=_get_float(values, "TEXT_READER_COPY_TIMEOUT", AppConfig.copy_timeout),
        request_timeout=_get_float(values, "TEXT_READER_REQUEST_TIMEOUT", AppConfig.request_timeout),
    )
