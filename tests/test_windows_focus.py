import unittest

from text_reader.windows_focus import ForegroundWindowTracker


class FakeUser32:
    def __init__(self, foreground_hwnds, pid_by_hwnd, iconic_hwnds=None):
        self.foreground_hwnds = list(foreground_hwnds)
        self.pid_by_hwnd = dict(pid_by_hwnd)
        self.iconic_hwnds = set(iconic_hwnds or [])
        self.focused = []
        self.attached = []
        self.show_calls = []

    def GetForegroundWindow(self):
        if self.foreground_hwnds:
            return self.foreground_hwnds.pop(0)
        return 0

    def GetWindowThreadProcessId(self, hwnd, pid_ptr):
        pid = self.pid_by_hwnd.get(hwnd, 0)
        if pid_ptr:
            pid_ptr.contents.value = pid
        return pid + 1000

    def AttachThreadInput(self, source_thread, target_thread, attach):
        self.attached.append((source_thread, target_thread, attach))
        return True

    def IsWindow(self, hwnd):
        return hwnd in self.pid_by_hwnd

    def IsIconic(self, hwnd):
        return hwnd in self.iconic_hwnds

    def ShowWindow(self, hwnd, command):
        self.show_calls.append((hwnd, command))
        return True

    def SetForegroundWindow(self, hwnd):
        self.focused.append(hwnd)
        return True


class FakeKernel32:
    def GetCurrentThreadId(self):
        return 777


class WindowsFocusTests(unittest.TestCase):
    def test_sample_ignores_any_window_owned_by_current_process(self):
        user32 = FakeUser32(
            foreground_hwnds=[200, 300],
            pid_by_hwnd={200: 42, 300: 99},
        )
        tracker = ForegroundWindowTracker(
            own_hwnd=100,
            own_process_id=42,
            user32=user32,
            kernel32=FakeKernel32(),
        )
        tracker.last_external_hwnd = 300

        tracker.sample()

        self.assertEqual(tracker.last_external_hwnd, 300)

    def test_sample_tracks_external_window_from_another_process(self):
        user32 = FakeUser32(
            foreground_hwnds=[300],
            pid_by_hwnd={300: 99},
        )
        tracker = ForegroundWindowTracker(
            own_hwnd=100,
            own_process_id=42,
            user32=user32,
            kernel32=FakeKernel32(),
        )

        tracker.sample()

        self.assertEqual(tracker.last_external_hwnd, 300)

    def test_focus_last_external_refocuses_tracked_window(self):
        user32 = FakeUser32(
            foreground_hwnds=[100],
            pid_by_hwnd={100: 42, 300: 99},
        )
        tracker = ForegroundWindowTracker(
            own_hwnd=100,
            own_process_id=42,
            user32=user32,
            kernel32=FakeKernel32(),
        )
        tracker.last_external_hwnd = 300

        tracker.focus_last_external(delay=0)

        self.assertEqual(user32.focused, [300])

    def test_focus_last_external_does_not_restore_window_when_already_visible(self):
        user32 = FakeUser32(
            foreground_hwnds=[100],
            pid_by_hwnd={100: 42, 300: 99},
        )
        tracker = ForegroundWindowTracker(
            own_hwnd=100,
            own_process_id=42,
            user32=user32,
            kernel32=FakeKernel32(),
        )
        tracker.last_external_hwnd = 300

        tracker.focus_last_external(delay=0)

        self.assertEqual(user32.show_calls, [])

    def test_focus_last_external_restores_only_minimized_windows(self):
        user32 = FakeUser32(
            foreground_hwnds=[100],
            pid_by_hwnd={100: 42, 300: 99},
            iconic_hwnds={300},
        )
        tracker = ForegroundWindowTracker(
            own_hwnd=100,
            own_process_id=42,
            user32=user32,
            kernel32=FakeKernel32(),
        )
        tracker.last_external_hwnd = 300

        tracker.focus_last_external(delay=0)

        self.assertEqual(user32.show_calls, [(300, 9)])


if __name__ == "__main__":
    unittest.main()
