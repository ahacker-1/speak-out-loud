import unittest

from text_reader.tray import TrayCallbacks, TrayController


class TrayTests(unittest.TestCase):
    def test_dispatch_command_invokes_matching_callback(self):
        calls = []
        controller = TrayController(
            callbacks=TrayCallbacks(
                speak=lambda: calls.append("speak"),
                play=lambda: calls.append("play"),
                pause=lambda: calls.append("pause"),
                stop=lambda: calls.append("stop"),
                show=lambda: calls.append("show"),
                settings=lambda: calls.append("settings"),
                quit=lambda: calls.append("quit"),
            )
        )

        for command_id in (
            controller.ID_SPEAK,
            controller.ID_PLAY,
            controller.ID_PAUSE,
            controller.ID_STOP,
            controller.ID_SHOW,
            controller.ID_SETTINGS,
            controller.ID_QUIT,
        ):
            controller._dispatch_command(command_id)

        self.assertEqual(calls, ["speak", "play", "pause", "stop", "show", "settings", "quit"])

    def test_stop_before_start_is_noop(self):
        controller = TrayController(callbacks=TrayCallbacks())

        controller.stop()

        self.assertIsNone(controller.hwnd)

    def test_menu_label_order_is_stable(self):
        self.assertEqual(
            TrayController.MENU_ITEMS,
            (
                (TrayController.ID_SPEAK, "Speak Out Loud"),
                (TrayController.ID_PLAY, "Play"),
                (TrayController.ID_PAUSE, "Pause"),
                (TrayController.ID_STOP, "Stop"),
                (0, ""),
                (TrayController.ID_SHOW, "Show Window"),
                (TrayController.ID_SETTINGS, "Settings"),
                (TrayController.ID_QUIT, "Quit"),
            ),
        )


if __name__ == "__main__":
    unittest.main()
