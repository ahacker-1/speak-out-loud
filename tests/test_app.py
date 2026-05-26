import queue
import unittest
from unittest.mock import patch

from text_reader.app import TextReaderApp, build_selection_reader, build_tray_controller


class FakeFocusTracker:
    def __init__(self):
        self.sampled = False

    def sample(self):
        self.sampled = True

    def focus_last_external(self):
        pass


class FakeSelectionReader:
    def read_selected_text(self):
        return "selected text"


class FakeReader:
    def __init__(self):
        self.spoken_text = None

    def speak(self, text):
        self.spoken_text = text


class FakeMouseButton:
    name = "right"


class FakeRoot:
    def __init__(self):
        self.after_call = None

    def after(self, delay_ms, callback):
        self.after_call = (delay_ms, callback)


class FakeStatusVar:
    def __init__(self):
        self.messages = []

    def set(self, message):
        self.messages.append(message)


class FakeMenu:
    instances = []

    def __init__(self, _root, tearoff=False):
        self.tearoff = tearoff
        self.labels = []
        self.popup_at = None
        self.released = False
        FakeMenu.instances.append(self)

    def add_command(self, label, command):
        self.labels.append(label)

    def add_separator(self):
        self.labels.append("---")

    def tk_popup(self, x, y):
        self.popup_at = (x, y)

    def grab_release(self):
        self.released = True


class AppThreadingTests(unittest.TestCase):
    def test_build_selection_reader_prefers_uia_then_clipboard_fallback(self):
        focus_tracker = FakeFocusTracker()
        config = type("Config", (), {"copy_timeout": 0.75})()

        with (
            patch("text_reader.app.PynputCopier") as copier_class,
            patch("text_reader.app.UIAutomationSelectionReader") as uia_class,
            patch("text_reader.app.SelectionReader") as selection_class,
        ):
            result = build_selection_reader(config, focus_tracker)

        self.assertEqual(result, selection_class.return_value)
        uia_class.assert_called_once_with(focus_before_read=focus_tracker.focus_last_external)
        copier_class.assert_called_once_with(focus_before_copy=focus_tracker.focus_last_external)
        selection_class.assert_called_once_with(
            copier=copier_class.return_value,
            direct_reader=uia_class.return_value,
            timeout=0.75,
        )

    def test_build_tray_controller_queues_ui_commands(self):
        command_queue = queue.Queue()
        controller = build_tray_controller(command_queue)

        controller.callbacks.speak()
        controller.callbacks.play()
        controller.callbacks.pause()
        controller.callbacks.stop()
        controller.callbacks.show()
        controller.callbacks.settings()
        controller.callbacks.quit()

        self.assertEqual(
            [command_queue.get_nowait() for _ in range(7)],
            ["speak_selection", "play", "pause", "stop", "show_window", "settings", "quit_app"],
        )

    def test_hotkey_callback_queues_ui_work_without_touching_tk_from_listener_thread(self):
        app = TextReaderApp.__new__(TextReaderApp)
        app.command_queue = queue.Queue()
        app.focus_tracker = FakeFocusTracker()

        TextReaderApp._hotkey_callback(app)

        self.assertTrue(app.focus_tracker.sampled)
        self.assertEqual(app.command_queue.get_nowait(), "speak_selection")

    def test_selection_worker_raises_app_after_external_copy(self):
        app = TextReaderApp.__new__(TextReaderApp)
        app.status_queue = queue.Queue()
        app.command_queue = queue.Queue()
        app.selection_reader = FakeSelectionReader()
        app.reader = FakeReader()

        TextReaderApp._speak_selection_worker(app)

        self.assertEqual(app.reader.spoken_text, "selected text")
        self.assertEqual(app.command_queue.get_nowait(), "raise_app")

    def test_right_click_callback_queues_global_menu_from_listener_thread(self):
        app = TextReaderApp.__new__(TextReaderApp)
        app.command_queue = queue.Queue()
        app.focus_tracker = FakeFocusTracker()

        TextReaderApp._mouse_callback(app, 12.8, 48.2, FakeMouseButton(), pressed=False)

        self.assertTrue(app.focus_tracker.sampled)
        self.assertEqual(app.command_queue.get_nowait(), ("show_context_menu", 12, 48))

    def test_poll_status_handles_global_menu_command_on_tk_thread(self):
        app = TextReaderApp.__new__(TextReaderApp)
        app.command_queue = queue.Queue()
        app.status_queue = queue.Queue()
        app.root = FakeRoot()
        app.status_var = FakeStatusVar()
        captured = []
        app._show_context_menu = lambda x, y: captured.append((x, y))
        app.command_queue.put(("show_context_menu", 10, 20))

        TextReaderApp._poll_status(app)

        self.assertEqual(captured, [(10, 20)])
        self.assertEqual(app.root.after_call[0], 100)

    def test_poll_status_handles_tray_commands_on_tk_thread(self):
        app = TextReaderApp.__new__(TextReaderApp)
        app.command_queue = queue.Queue()
        app.status_queue = queue.Queue()
        app.root = FakeRoot()
        app.status_var = FakeStatusVar()
        captured = []
        app.play = lambda: captured.append("play")
        app.pause = lambda: captured.append("pause")
        app.stop = lambda: captured.append("stop")
        app._raise_app = lambda: captured.append("show")
        app.open_settings = lambda: captured.append("settings")
        app.close = lambda: captured.append("quit")
        for command in ("play", "pause", "stop", "show_window", "settings", "quit_app"):
            app.command_queue.put(command)

        TextReaderApp._poll_status(app)

        self.assertEqual(captured, ["play", "pause", "stop", "show", "settings", "quit"])

    def test_context_menu_contains_speech_controls(self):
        app = TextReaderApp.__new__(TextReaderApp)
        app.root = object()
        FakeMenu.instances = []

        with patch("text_reader.app.tk.Menu", FakeMenu):
            TextReaderApp._show_context_menu(app, 5, 7)

        menu = FakeMenu.instances[0]
        self.assertEqual(menu.popup_at, (5, 7))
        self.assertTrue(menu.released)
        self.assertEqual(menu.labels, ["Speak Out Loud", "---", "Play", "Pause", "Stop", "---", "Settings"])


if __name__ == "__main__":
    unittest.main()
