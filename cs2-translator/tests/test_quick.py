import sys
import queue
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, call
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop import choose_mic
from quick import Quick, ChatGate


class AutoTests(unittest.TestCase):
    def test_mic(self):
        rows = [(1, "CABLE Output"), (2, "Microphone"), (3, "麦克风")]
        self.assertEqual(choose_mic(rows, 3), 3)
        self.assertEqual(choose_mic(rows, 1), 2)
        self.assertIsNone(choose_mic(rows[:1], 1))


    def setUp(self):
        self.ui = object.__new__(Quick)
        self.ui.root = Mock()
        self.ui.session = Mock(turn=1)
        self.ui.line = Mock()
        self.ui.status = Mock()
        self.ui.events = queue.Queue()
        self.ui.window = 44
        self.ui.pending = (1, "go B", time.monotonic()+20)
        self.ui.gate = ChatGate()
        self.ui.root.clipboard_get.return_value = "go B"

    def test_shots_never_open_chat(self):
        gate = ChatGate()
        for key in ({1}, set(), {1}, set()):
            self.assertIsNone(gate.update(key, True))

    def test_click_region(self):
        gate = ChatGate()
        gate.update({85}, False)
        gate.update({1}, False)
        self.assertIsNone(gate.update(set(), False))
        gate.update({1}, True)
        self.assertEqual(gate.update(set(), True), "paste")

    def test_cancel(self):
        for key in (13, 27):
            gate = ChatGate()
            gate.update({89}, False)
            self.assertEqual(gate.update({key}, True), "cancel")
            gate.update({1}, True)
            self.assertIsNone(gate.update(set(), True))

    @patch("quick.paste_chat")
    @patch("quick.game_window", return_value=44)
    @patch("quick.chat_input")
    def test_own_speech_only(self, inputs, window, paste):
        self.ui.pending = None
        self.ui.events.put(("draft", (1, "zh", "去B", "go B")))
        self.ui.events.put(("incoming", ("en", "go A", "去A")))
        self.ui.poll()
        self.ui.root.clipboard_clear.assert_not_called()
        inputs.side_effect = [({89}, False), (set(), False), ({1}, True), (set(), True)]
        for _ in range(3):
            self.ui.watch()
            paste.assert_not_called()
        self.ui.watch()
        self.ui.watch()
        self.ui.root.clipboard_append.assert_called_once_with("go B")
        paste.assert_called_once_with()

    @patch("quick.game_window", return_value=None)
    def test_switch(self, window):
        self.ui.watch()
        self.assertIsNone(self.ui.pending)
        self.ui.root.clipboard_clear.assert_not_called()

    @patch("quick.game_window", return_value=44)
    def test_stale(self, window):
        self.ui.pending = (1, "old", time.monotonic()-1)
        self.ui.watch()
        self.assertIsNone(self.ui.pending)

    def test_automatic_direction(self):
        from core import Session
        s = Session(dict(local=True, target_lang="", speak=False), Mock())
        self.assertEqual(s.reply_target(), "en")
        for code in ("ru", "ja", "ko", "en", "fr"):
            s.remember_language(code, True)
            self.assertEqual(s.reply_target(code), "zh")
            s.remember_language("zh", True)
            s.remember_language("ja", False)
            self.assertEqual(s.reply_target("zh"), code)
        at_press = s.reply_target()
        s.remember_language("ja", True)
        self.assertEqual(s.reply_target("zh", at_press), "fr")
        self.assertEqual(s.reply_target(), "ja")

    def test_preview_stays_visible_and_never_pastes(self):
        self.ui.events.put(("preview", (1, "ru", "Привет", "你好")))
        self.ui.events.put(("incoming", ("en", "go A", "去A")))
        self.ui.poll()
        self.ui.line.set.assert_called_once_with("你好")
        self.assertIsNone(self.ui.pending)
        self.ui.root.clipboard_clear.assert_not_called()
        self.ui.preview_until = 0
        self.ui.poll()
        self.ui.line.set.assert_called_with("去A")
        self.assertIsNone(self.ui.pending)
