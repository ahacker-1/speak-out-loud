import tempfile
import unittest
from pathlib import Path

from text_reader.settings_store import update_env_file
from text_reader.startup import set_startup_enabled


class SettingsStoreTests(unittest.TestCase):
    def test_update_env_file_preserves_secret_and_comments(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            env_path.write_text(
                "# local config\n"
                "OPENAI_API_KEY=test-do-not-touch\n"
                "OPENAI_TTS_VOICE=marin\n",
                encoding="utf-8",
            )

            update_env_file(
                env_path,
                {
                    "OPENAI_TTS_VOICE": "ash",
                    "OPENAI_TTS_SPEED": "1.25",
                    "TEXT_READER_RIGHT_CLICK_MENU": "0",
                },
            )

            contents = env_path.read_text(encoding="utf-8")

        self.assertIn("# local config", contents)
        self.assertIn("OPENAI_API_KEY=test-do-not-touch", contents)
        self.assertIn("OPENAI_TTS_VOICE=ash", contents)
        self.assertIn("OPENAI_TTS_SPEED=1.25", contents)
        self.assertIn("TEXT_READER_RIGHT_CLICK_MENU=0", contents)

    def test_startup_enable_uses_injected_shortcut_writer(self):
        calls = []
        with tempfile.TemporaryDirectory() as temp_dir:
            shortcut_path = Path(temp_dir) / "Speak Out Loud.lnk"
            workspace = Path(temp_dir) / "app"

            set_startup_enabled(
                True,
                workspace=workspace,
                shortcut_path=shortcut_path,
                shortcut_writer=lambda path, cwd: calls.append((path, cwd)),
            )

        self.assertEqual(calls, [(shortcut_path, workspace)])

    def test_startup_disable_removes_shortcut(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            shortcut_path = Path(temp_dir) / "Speak Out Loud.lnk"
            shortcut_path.write_text("shortcut", encoding="utf-8")

            set_startup_enabled(False, shortcut_path=shortcut_path)

            self.assertFalse(shortcut_path.exists())


if __name__ == "__main__":
    unittest.main()
