import sys
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop


class DesktopTests(unittest.TestCase):
    @patch.object(sys, 'platform', 'linux')
    def test_hold_and_stop(self):
        keys = desktop.Keys()
        keys.hold(0x77, True)
        self.assertTrue(keys.down(0x77))
        self.assertFalse(keys.down(0x78))
        keys.stop()
        self.assertFalse(keys.down(0x77))

    def test_routed_sources(self):
        sd = MagicMock()
        sd.query_hostapis.return_value = [{'name':'CoreAudio'}]
        sd.query_devices.return_value = [
            dict(hostapi=0, name='Route', max_input_channels=2, max_output_channels=0),
            dict(hostapi=0, name='Out', max_input_channels=0, max_output_channels=2)]
        with patch.dict(sys.modules, {'sounddevice':sd}), patch.object(sys,'platform','darwin'):
            src, mic, out = desktop.device_catalog()
            self.assertEqual(src, mic)
            self.assertEqual([i for i,_ in out], [1])
            self.assertEqual([i for i,_ in src], [0])

    @patch('desktop.subprocess.run')
    def test_linux_voice(self, run):
        with patch.object(sys, 'platform','linux'):
            desktop.local_speech('bonjour', 'fr', 'v.wav')
        self.assertEqual(run.call_args.args[0][:3], ['espeak-ng','-v','fr'])
        self.assertEqual(run.call_args.kwargs['input'], b'bonjour')

    @patch('desktop.subprocess.check_output', return_value='Some Voice   ja_JP    # text')
    @patch('desktop.subprocess.run')
    def test_mac_voice(self, run, voices):
        with patch.object(sys, 'platform','darwin'):
            desktop.local_speech('abc', 'ja', 'v.wav')
            self.assertEqual(run.call_args.args[0][:3], ['say','-v','Some Voice'])
            with self.assertRaises(RuntimeError):
                desktop.local_speech('abc','fr','v.wav')
