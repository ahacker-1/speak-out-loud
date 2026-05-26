from __future__ import annotations

from collections.abc import Callable


class UIAutomationSelectionReader:
    def __init__(
        self,
        focus_before_read: Callable[[], None] | None = None,
        automation_factory=None,
        uia_module=None,
    ):
        self.focus_before_read = focus_before_read
        self.automation_factory = automation_factory
        self.uia_module = uia_module

    def read_selected_text(self) -> str:
        if self.focus_before_read:
            self.focus_before_read()

        try:
            if self.automation_factory:
                return self._read_from_automation(
                    self.automation_factory(),
                    self.uia_module,
                )
            return self._read_with_comtypes()
        except Exception:
            return ""

    def _read_with_comtypes(self) -> str:
        try:
            import comtypes
            import comtypes.client
        except ImportError:
            return ""

        comtypes.CoInitialize()
        try:
            comtypes.client.GetModule("UIAutomationCore.dll")
            import comtypes.gen.UIAutomationClient as uia

            automation = comtypes.client.CreateObject(
                uia.CUIAutomation,
                interface=uia.IUIAutomation,
            )
            return self._read_from_automation(automation, uia)
        finally:
            comtypes.CoUninitialize()

    def _read_from_automation(self, automation, uia_module) -> str:
        if automation is None or uia_module is None:
            return ""
        element = automation.GetFocusedElement()
        if element is None:
            return ""

        pattern = element.GetCurrentPattern(uia_module.UIA_TextPatternId)
        if not pattern:
            return ""

        if hasattr(pattern, "QueryInterface"):
            pattern = pattern.QueryInterface(uia_module.IUIAutomationTextPattern)

        ranges = pattern.GetSelection()
        parts: list[str] = []
        for index in range(getattr(ranges, "Length", 0)):
            text_range = ranges.GetElement(index)
            text = _get_range_text(text_range)
            if text and text.strip():
                parts.append(text.strip())
        return "\n".join(parts).strip()


def _get_range_text(text_range) -> str:
    try:
        return text_range.GetText(-1)
    except Exception:
        return text_range.GetText(100000)
