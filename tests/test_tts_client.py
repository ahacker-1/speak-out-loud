import threading
import unittest

import httpx

from text_reader.config import AppConfig
from text_reader.tts_client import OpenAITtsClient


class TtsClientTests(unittest.TestCase):
    def test_stream_speech_posts_expected_payload_and_streams_bytes(self):
        seen = {}

        def handler(request):
            seen["authorization"] = request.headers.get("authorization")
            seen["payload"] = request.read().decode("utf-8")
            return httpx.Response(200, content=b"abc123")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        tts = OpenAITtsClient(
            AppConfig(api_key="test-client-key", voice="cedar", speed=1.35, instructions="Read plainly."),
            http_client=client,
        )

        parts = list(tts.stream_speech("Hello world", stop_event=threading.Event()))

        self.assertEqual(parts, [b"abc123"])
        self.assertEqual(seen["authorization"], "Bearer test-client-key")
        self.assertIn('"model":"gpt-4o-mini-tts"', seen["payload"])
        self.assertIn('"voice":"cedar"', seen["payload"])
        self.assertIn('"speed":1.35', seen["payload"])
        self.assertIn('"input":"Hello world"', seen["payload"])
        self.assertIn('"response_format":"pcm"', seen["payload"])
        self.assertIn('"instructions":"Read plainly."', seen["payload"])

    def test_stream_speech_requires_api_key(self):
        tts = OpenAITtsClient(AppConfig(api_key=""))

        with self.assertRaises(RuntimeError):
            list(tts.stream_speech("Hello"))

    def test_stream_speech_retries_transient_status_then_succeeds(self):
        calls = {"count": 0}

        def handler(_request):
            calls["count"] += 1
            if calls["count"] == 1:
                return httpx.Response(429, content=b"slow down")
            return httpx.Response(200, content=b"ok-audio")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        tts = OpenAITtsClient(AppConfig(api_key="test-client-key"), http_client=client)

        self.assertEqual(list(tts.stream_speech("Hello")), [b"ok-audio"])
        self.assertEqual(calls["count"], 2)

    def test_stream_speech_non_retryable_error_does_not_leak_api_key(self):
        def handler(_request):
            return httpx.Response(400, content=b"bad request")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        tts = OpenAITtsClient(AppConfig(api_key="test-secret-key"), http_client=client)

        with self.assertRaises(RuntimeError) as context:
            list(tts.stream_speech("Hello"))

        self.assertIn("400", str(context.exception))
        self.assertNotIn("test-secret-key", str(context.exception))


if __name__ == "__main__":
    unittest.main()
