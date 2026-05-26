import os
import tempfile
import unittest
from unittest.mock import patch

from text_reader.config import AppConfig, load_config


class ConfigTests(unittest.TestCase):
    def test_load_config_uses_environment_without_persisting_secret(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-config-key"}, clear=True):
            config = load_config(env_file=None)

        self.assertIsInstance(config, AppConfig)
        self.assertEqual(config.api_key, "test-config-key")
        self.assertEqual(config.model, "gpt-4o-mini-tts")
        self.assertEqual(config.voice, "marin")
        self.assertEqual(config.speed, 1.25)
        self.assertEqual(config.response_format, "pcm")

    def test_load_config_reads_dotenv_over_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = os.path.join(temp_dir, ".env")
            with open(env_path, "w", encoding="utf-8") as handle:
                handle.write(
                    "OPENAI_API_KEY=test-dotenv-key\n"
                    "OPENAI_TTS_VOICE=cedar\n"
                    "OPENAI_TTS_SPEED=1.35\n"
                    "TEXT_READER_MAX_CHARS=1200\n"
                    "TEXT_READER_HOTKEY=<ctrl>+<alt>+r\n"
                    "TEXT_READER_RIGHT_CLICK_MENU=0\n"
                )

            with patch.dict(os.environ, {}, clear=True):
                config = load_config(env_file=env_path)

        self.assertEqual(config.api_key, "test-dotenv-key")
        self.assertEqual(config.voice, "cedar")
        self.assertEqual(config.speed, 1.35)
        self.assertEqual(config.max_chars, 1200)
        self.assertEqual(config.hotkey, "<ctrl>+<alt>+r")
        self.assertFalse(config.right_click_menu)

    def test_tts_speed_is_clamped_to_openai_supported_range(self):
        with patch.dict(os.environ, {"OPENAI_TTS_SPEED": "9"}, clear=True):
            fast_config = load_config(env_file=None)
        with patch.dict(os.environ, {"OPENAI_TTS_SPEED": "0.01"}, clear=True):
            slow_config = load_config(env_file=None)
        with patch.dict(os.environ, {"OPENAI_TTS_SPEED": "not-a-number"}, clear=True):
            default_config = load_config(env_file=None)

        self.assertEqual(fast_config.speed, 4.0)
        self.assertEqual(slow_config.speed, 0.25)
        self.assertEqual(default_config.speed, 1.25)

    def test_endpoint_override_is_ignored_by_default_to_protect_api_key(self):
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "test-config-key",
                "OPENAI_TTS_ENDPOINT": "https://example.invalid/steal-key",
            },
            clear=True,
        ):
            config = load_config(env_file=None)

        self.assertEqual(config.endpoint, "https://api.openai.com/v1/audio/speech")

    def test_config_masks_key_for_status(self):
        config = AppConfig(api_key="key1234567890abcdef")

        self.assertEqual(config.masked_key, "key...cdef")


if __name__ == "__main__":
    unittest.main()
