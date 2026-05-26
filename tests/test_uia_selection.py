import unittest

from text_reader.uia_selection import UIAutomationSelectionReader


class FakeUiaModule:
    UIA_TextPatternId = 10014
    IUIAutomationTextPattern = object


class FakeTextRange:
    def __init__(self, text):
        self.text = text

    def GetText(self, _max_length):
        return self.text


class FakeRangeArray:
    def __init__(self, ranges):
        self.ranges = ranges
        self.Length = len(ranges)

    def GetElement(self, index):
        return self.ranges[index]


class FakeTextPattern:
    def __init__(self, ranges):
        self.ranges = ranges

    def GetSelection(self):
        return FakeRangeArray(self.ranges)


class FakeUnknownPattern:
    def __init__(self, pattern):
        self.pattern = pattern

    def QueryInterface(self, _interface):
        return self.pattern


class FakeElement:
    def __init__(self, pattern=None, error=None):
        self.pattern = pattern
        self.error = error

    def GetCurrentPattern(self, _pattern_id):
        if self.error:
            raise self.error
        return self.pattern


class FakeAutomation:
    def __init__(self, element):
        self.element = element

    def GetFocusedElement(self):
        return self.element


class UiaSelectionTests(unittest.TestCase):
    def test_reads_selected_text_from_text_pattern(self):
        pattern = FakeUnknownPattern(FakeTextPattern([FakeTextRange(" selected text ")]))
        reader = UIAutomationSelectionReader(
            automation_factory=lambda: FakeAutomation(FakeElement(pattern)),
            uia_module=FakeUiaModule,
        )

        self.assertEqual(reader.read_selected_text(), "selected text")

    def test_joins_multiple_selected_text_ranges(self):
        pattern = FakeUnknownPattern(
            FakeTextPattern([FakeTextRange("first"), FakeTextRange("second")])
        )
        reader = UIAutomationSelectionReader(
            automation_factory=lambda: FakeAutomation(FakeElement(pattern)),
            uia_module=FakeUiaModule,
        )

        self.assertEqual(reader.read_selected_text(), "first\nsecond")

    def test_focuses_external_window_before_reading(self):
        calls = []
        pattern = FakeUnknownPattern(FakeTextPattern([FakeTextRange("text")]))
        reader = UIAutomationSelectionReader(
            focus_before_read=lambda: calls.append("focus"),
            automation_factory=lambda: FakeAutomation(FakeElement(pattern)),
            uia_module=FakeUiaModule,
        )

        self.assertEqual(reader.read_selected_text(), "text")
        self.assertEqual(calls, ["focus"])

    def test_returns_empty_when_text_pattern_is_unavailable(self):
        reader = UIAutomationSelectionReader(
            automation_factory=lambda: FakeAutomation(FakeElement(error=RuntimeError("no pattern"))),
            uia_module=FakeUiaModule,
        )

        self.assertEqual(reader.read_selected_text(), "")


if __name__ == "__main__":
    unittest.main()
