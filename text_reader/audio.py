from __future__ import annotations

import threading
from collections.abc import Iterable


class SoundDeviceSpeaker:
    def __init__(self, sample_rate: int = 24000, channels: int = 1):
        self.sample_rate = sample_rate
        self.channels = channels
        self.bytes_per_sample = 2

    def play(
        self,
        audio_parts: Iterable[bytes],
        stop_event: threading.Event,
        pause_event: threading.Event | None = None,
    ) -> None:
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError(
                "The sounddevice package is required for playback. Run install.cmd first."
            ) from exc

        with sd.RawOutputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="int16",
        ) as stream:
            pending = b""
            for part in audio_parts:
                if stop_event.is_set():
                    break
                while pause_event and pause_event.is_set() and not stop_event.is_set():
                    stop_event.wait(0.05)
                if part:
                    data = pending + part
                    write_length = len(data) - (len(data) % self.bytes_per_sample)
                    if write_length:
                        stream.write(data[:write_length])
                    pending = data[write_length:]
