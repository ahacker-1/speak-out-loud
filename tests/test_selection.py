import unittest

from text_reader.selection import SelectionReader


class FakeClipboard:
    def __init__(self, initial="", copied=""):
        self.value = initial
        self.copied = copied
        self.formats = {"text": initial, "image/png": b"original-image"}

    def get_text(self):
        return self.value

    def set_text(self, text):
        self.value = text
        self.formats = {"text": text}

    def snapshot(self):
        return dict(self.formats)

    def restore(self, snapshot):
        self.formats = dict(snapshot)
        self.value = self.formats.get("text", "")


class FakeCopier:
    def __init__(self, clipboard, copy=True):
        self.clipboard = clipboard
        self.copy = copy
        self.calls = 0

    def copy_selection(self):
        self.calls += 1
        if self.copy:
            self.clipboard.value = self.clipboard.copied


class FakeDirectReader:
    def __init__(self, text="", error=None):
        self.text = text
        self.error = error
        self.calls = 0

    def read_selected_text(self):
        self.calls += 1
        if self.error:
            raise self.error
        return self.text


class SelectionTests(unittest.TestCase):
    def test_read_selected_text_uses_direct_reader_before_clipboard_copy(self):
        clipboard = FakeClipboard(initial="original clipboard", copied="clipboard selected")
        copier = FakeCopier(clipboard)
        direct_reader = FakeDirectReader("direct selected")
        reader = SelectionReader(
            clipboard=clipboard,
            copier=copier,
            direct_reader=direct_reader,
            poll_interval=0.001,
        )

        text = reader.read_selected_text()

        self.assertEqual(text, "direct selected")
        self.assertEqual(direct_reader.calls, 1)
        self.assertEqual(copier.calls, 0)
        self.assertEqual(clipboard.value, "original clipboard")

    def test_read_selected_text_falls_back_to_clipboard_when_direct_reader_returns_empty(self):
        clipboard = FakeClipboard(initial="original clipboard", copied="clipboard selected")
        copier = FakeCopier(clipboard)
        reader = SelectionReader(
            clipboard=clipboard,
            copier=copier,
            direct_reader=FakeDirectReader(""),
            poll_interval=0.001,
        )

        self.assertEqual(reader.read_selected_text(), "clipboard selected")
        self.assertEqual(copier.calls, 1)

    def test_read_selected_text_falls_back_to_clipboard_when_direct_reader_errors(self):
        clipboard = FakeClipboard(initial="original clipboard", copied="clipboard selected")
        copier = FakeCopier(clipboard)
        reader = SelectionReader(
            clipboard=clipboard,
            copier=copier,
            direct_reader=FakeDirectReader(error=RuntimeError("uia failed")),
            poll_interval=0.001,
        )

        self.assertEqual(reader.read_selected_text(), "clipboard selected")
        self.assertEqual(copier.calls, 1)

    def test_read_selected_text_restores_original_clipboard(self):
        clipboard = FakeClipboard(initial="original clipboard", copied="selected text")
        reader = SelectionReader(clipboard=clipboard, copier=FakeCopier(clipboard), poll_interval=0.001)

        text = reader.read_selected_text()

        self.assertEqual(text, "selected text")
        self.assertEqual(clipboard.value, "original clipboard")
        self.assertEqual(clipboard.formats["image/png"], b"original-image")

    def test_read_selected_text_returns_empty_when_selection_does_not_change_clipboard(self):
        clipboard = FakeClipboard(initial="same", copied="same")
        reader = SelectionReader(
            clipboard=clipboard,
            copier=FakeCopier(clipboard, copy=False),
            poll_interval=0.001,
            timeout=0.01,
        )

        self.assertEqual(reader.read_selected_text(), "")
        self.assertEqual(clipboard.value, "same")

    def test_read_selected_text_restores_non_text_formats_after_copy(self):
        clipboard = FakeClipboard(initial="text before", copied="selected text")
        clipboard.formats = {"image/png": b"raw image bytes", "custom": b"custom bytes"}
        reader = SelectionReader(clipboard=clipboard, copier=FakeCopier(clipboard), poll_interval=0.001)

        self.assertEqual(reader.read_selected_text(), "selected text")
        self.assertEqual(clipboard.formats, {"image/png": b"raw image bytes", "custom": b"custom bytes"})


if __name__ == "__main__":
    unittest.main()
