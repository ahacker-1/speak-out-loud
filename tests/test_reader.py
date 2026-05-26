import threading
import time
import unittest

from text_reader.reader import TextReader


class FakeTtsClient:
    def __init__(self, delay=0):
        self.inputs = []
        self.delay = delay

    def stream_speech(self, text, stop_event=None):
        self.inputs.append(text)
        for part in (b"pcm-a", b"pcm-b"):
            if stop_event and stop_event.is_set():
                return
            if self.delay:
                time.sleep(self.delay)
            yield part


class BlockingTtsClient:
    def __init__(self):
        self.inputs = []
        self.started_two = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()

    def stream_speech(self, text, stop_event=None):
        with self.lock:
            self.inputs.append(text)
            if len(self.inputs) >= 2:
                self.started_two.set()
        yield f"start:{text}".encode("utf-8")
        self.release.wait(timeout=5)
        yield f"end:{text}".encode("utf-8")


class FakeSpeaker:
    def __init__(self):
        self.parts = []
        self.closed = threading.Event()
        self.stopped = threading.Event()

    def play(self, audio_parts, stop_event, pause_event=None):
        for part in audio_parts:
            if stop_event.is_set():
                self.stopped.set()
                break
            while pause_event and pause_event.is_set() and not stop_event.is_set():
                time.sleep(0.005)
            self.parts.append(part)
        self.closed.set()


class ControlledSpeaker:
    def __init__(self):
        self.ready = threading.Event()
        self.start_playing = threading.Event()
        self.paused_seen = threading.Event()
        self.closed = threading.Event()
        self.parts = []

    def play(self, audio_parts, stop_event, pause_event=None):
        self.ready.set()
        self.start_playing.wait(timeout=2)
        for part in audio_parts:
            while pause_event and pause_event.is_set() and not stop_event.is_set():
                self.paused_seen.set()
                time.sleep(0.005)
            if stop_event.is_set():
                break
            self.parts.append(part)
        self.closed.set()


class ReaderTests(unittest.TestCase):
    def test_speak_streams_long_text_chunks_to_speaker_in_order(self):
        client = FakeTtsClient()
        speaker = FakeSpeaker()
        reader = TextReader(tts_client=client, speaker=speaker, max_chars=120)
        text = " ".join(f"word-{index}" for index in range(220))

        job = reader.speak(text)
        job.wait(timeout=5)

        self.assertTrue(speaker.closed.is_set())
        self.assertGreater(len(client.inputs), 5)
        self.assertEqual(speaker.parts, [part for _ in client.inputs for part in (b"pcm-a", b"pcm-b")])
        self.assertEqual(" ".join(client.inputs).split(), text.split())

    def test_speak_handles_very_large_text_without_losing_words(self):
        client = FakeTtsClient()
        speaker = FakeSpeaker()
        reader = TextReader(tts_client=client, speaker=speaker, max_chars=250)
        text = " ".join(f"word{index}" for index in range(5000))

        job = reader.speak(text)
        job.wait(timeout=10)

        self.assertGreater(len(client.inputs), 100)
        self.assertEqual(" ".join(client.inputs).split(), text.split())
        self.assertTrue(speaker.closed.is_set())

    def test_starting_new_job_stops_previous_job(self):
        slow_client = FakeTtsClient(delay=0.02)
        first_speaker = FakeSpeaker()
        reader = TextReader(tts_client=slow_client, speaker=first_speaker, max_chars=20)

        first_job = reader.speak(" ".join(str(index) for index in range(200)))
        second_speaker = FakeSpeaker()
        reader.speaker = second_speaker
        second_job = reader.speak("short text")
        second_job.wait(timeout=5)
        first_job.wait(timeout=5)

        self.assertTrue(first_job.stop_event.is_set())
        self.assertTrue(second_speaker.closed.is_set())

    def test_pause_and_resume_control_current_job_playback(self):
        client = FakeTtsClient()
        speaker = ControlledSpeaker()
        reader = TextReader(tts_client=client, speaker=speaker, max_chars=120)

        job = reader.speak("pause resume text")
        self.assertTrue(speaker.ready.wait(timeout=2))

        reader.pause()
        self.assertTrue(job.pause_event.is_set())
        speaker.start_playing.set()
        self.assertTrue(speaker.paused_seen.wait(timeout=2))
        self.assertEqual(speaker.parts, [])

        reader.resume()
        job.wait(timeout=5)

        self.assertFalse(job.pause_event.is_set())
        self.assertTrue(speaker.closed.is_set())
        self.assertGreater(len(speaker.parts), 0)

    def test_stop_while_paused_unblocks_and_discards_current_job(self):
        client = FakeTtsClient()
        speaker = ControlledSpeaker()
        reader = TextReader(tts_client=client, speaker=speaker, max_chars=120)

        job = reader.speak("stop paused text")
        self.assertTrue(speaker.ready.wait(timeout=2))
        reader.pause()
        speaker.start_playing.set()
        self.assertTrue(speaker.paused_seen.wait(timeout=2))

        reader.stop()
        job.wait(timeout=5)

        self.assertTrue(job.stop_event.is_set())
        self.assertTrue(speaker.closed.is_set())

    def test_prefetch_starts_next_chunk_before_current_chunk_finishes(self):
        client = BlockingTtsClient()
        speaker = FakeSpeaker()
        reader = TextReader(tts_client=client, speaker=speaker, max_chars=10, queue_size=2)

        job = reader.speak("alpha beta gamma delta epsilon")

        self.assertTrue(client.started_two.wait(timeout=2))
        client.release.set()
        job.wait(timeout=5)

        self.assertGreaterEqual(len(client.inputs), 2)
        self.assertTrue(speaker.closed.is_set())

    def test_empty_text_is_rejected(self):
        reader = TextReader(tts_client=FakeTtsClient(), speaker=FakeSpeaker())

        with self.assertRaises(ValueError):
            reader.speak("   \n\t")


if __name__ == "__main__":
    unittest.main()
