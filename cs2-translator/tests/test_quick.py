import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, call
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop import choose_mic
from quick import Quick


class AutoTests(unittest.TestCase):
    def test_mic(self):
        rows = [(1, "CABLE Output"), (2, "Microphone"), (3, "麦克风")]
        self.assertEqual(choose_mic(rows, 3), 3)
        self.assertEqual(choose_mic(rows, 1), 2)
        self.assertIsNone(choose_mic(rows[:1], 1))

    def setUp(self):
        self.ui = Mock(window=44)
        self.ui.session.turn = 1
        self.ui.root.clipboard_get.return_value = "go B"

    @patch("quick.chat_keys")
    @patch("quick.game_window", return_value=44)
    def test_draft(self, window, keys):
        Quick.fill(self.ui, 1, "go B")
        self.ui.root.after.call_args.args[1]()
        self.assertEqual(keys.call_args_list, [call(), call(paste=True)])

    @patch("quick.chat_keys")
    @patch("quick.game_window", side_effect=[44, None])
    def test_focus_lost(self, window, keys):
        Quick.fill(self.ui, 1, "go B")
        self.ui.root.after.call_args.args[1]()
        keys.assert_called_once_with()

    @patch("quick.chat_keys")
    @patch("quick.game_window", return_value=None)
    def test_outside(self, window, keys):
        Quick.fill(self.ui, 1, "go B")
        keys.assert_not_called()
        self.ui.root.clipboard_clear.assert_not_called()

    @patch("quick.chat_keys")
    @patch("quick.game_window", return_value=44)
    def test_new_recording(self, window, keys):
        Quick.fill(self.ui, 1, "go B")
        self.ui.session.turn = 2
        self.ui.root.after.call_args.args[1]()
        keys.assert_called_once_with()
