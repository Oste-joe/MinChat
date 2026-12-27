import importlib.util
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch


ROOT = Path(__file__).parent


def load_actions():
    pyautogui = ModuleType("pyautogui")
    pyautogui.size = Mock(return_value=(1920, 1080))
    camera = ModuleType("camera")
    camera.showing = nullcontext
    screen = ModuleType("screen")
    screen.click = Mock()
    screen.search_and_click = Mock(return_value=True)

    with patch.dict(sys.modules, {
        "pyautogui": pyautogui,
        "camera": camera,
        "screen": screen,
    }):
        spec = importlib.util.spec_from_file_location(
            "_snapbridge_actions_test", ROOT / "actions.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module, screen


class SendStreaksTests(unittest.TestCase):
    def setUp(self):
        self.actions, self.screen = load_actions()
        self.positions = {
            "ghost": (1, 1), "camera": (2, 2), "shutter": (3, 3),
            "send_to": (4, 4), "send_search": (5, 5),
            "list_edge": (600, 0), "send_button": (7, 7),
        }

    def test_dry_run_never_marks_or_sends(self):
        mark_sent = Mock()

        self.actions.send_streaks(
            self.positions, True, ["Alex"], before_send=mark_sent)

        mark_sent.assert_not_called()
        self.assertNotIn(
            (self.positions["send_button"], 3),
            [call.args for call in self.screen.click.call_args_list])

    def test_live_run_marks_only_after_recipient_is_selected(self):
        events = []
        mark_sent = Mock(side_effect=lambda: events.append("marked"))
        self.screen.click.side_effect = lambda point, *_: (
            events.append("sent") if point == self.positions["send_button"] else None)

        self.actions.send_streaks(
            self.positions, False, ["Alex"], before_send=mark_sent)

        self.assertEqual(events, ["marked", "sent"])

    def test_missing_recipients_do_not_mark_or_send(self):
        mark_sent = Mock()
        self.screen.search_and_click.return_value = False

        self.actions.send_streaks(
            self.positions, False, ["Alex"], before_send=mark_sent)

        mark_sent.assert_not_called()
        self.assertNotIn(
            (self.positions["send_button"], 3),
            [call.args for call in self.screen.click.call_args_list])


if __name__ == "__main__":
    unittest.main()
