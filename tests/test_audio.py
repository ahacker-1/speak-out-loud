import sys
import threading
import time
import types
import unittest
from unittest.mock import patch

from text_reader.audio import SoundDeviceSpeaker


class FakeRawOutputStream:
    writes = []

    def __init__(self, **_kwargs):
        pass

    def __enter__(self):
        FakeRawOutputStream.writes = []
        return self

    def __exit__(self, _exc_type, _exc, _tb):
        return False

    def write(self, data):
        if len(data) % 2:
            raise ValueError("len(data) not divisible by samplesize")
        FakeRawOutputStream.writes.append(bytes(data))


class AudioTests(unittest.TestCase):
    def test_speaker_buffers_partial_pcm_samples_between_stream_chunks(self):
        fake_sounddevice = types.SimpleNamespace(RawOutputStream=FakeRawOutputStream)
        speaker = SoundDeviceSpeaker(sample_rate=24000, channels=1)

        with patch.dict(sys.modules, {"sounddevice": fake_sounddevice}):
            speaker.play([b"a", b"bc", b"d"], threading.Event())

        self.assertEqual(FakeRawOutputStream.writes, [b"ab", b"cd"])

    def test_speaker_drops_trailing_incomplete_sample_instead_of_crashing(self):
        fake_sounddevice = types.SimpleNamespace(RawOutputStream=FakeRawOutputStream)
        speaker = SoundDeviceSpeaker(sample_rate=24000, channels=1)

        with patch.dict(sys.modules, {"sounddevice": fake_sounddevice}):
            speaker.play([b"a", b"bc"], threading.Event())

        self.assertEqual(FakeRawOutputStream.writes, [b"ab"])

    def test_speaker_waits_while_paused(self):
        fake_sounddevice = types.SimpleNamespace(RawOutputStream=FakeRawOutputStream)
        speaker = SoundDeviceSpeaker(sample_rate=24000, channels=1)
        pause_event = threading.Event()
        pause_event.set()
        stop_event = threading.Event()

        thread = threading.Thread(
            target=lambda: speaker.play([b"ab"], stop_event, pause_event),
            daemon=True,
        )

        with patch.dict(sys.modules, {"sounddevice": fake_sounddevice}):
            thread.start()
            time.sleep(0.05)
            self.assertEqual(FakeRawOutputStream.writes, [])
            pause_event.clear()
            thread.join(timeout=2)

        self.assertFalse(thread.is_alive())
        self.assertEqual(FakeRawOutputStream.writes, [b"ab"])


if __name__ == "__main__":
    unittest.main()
