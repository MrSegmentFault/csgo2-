import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hardware


class HardwareTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(next(hardware.plan("auto", "auto", 5500)), ("cuda", "small"))
        self.assertEqual(next(hardware.plan("auto", "auto", 4095)), ("cpu", "base"))
        self.assertEqual(next(hardware.plan("auto", "auto", None)), ("cpu", "base"))
        self.assertEqual(next(hardware.plan("cpu", "small", 10000)), ("cpu", "small"))
        self.assertEqual(next(hardware.plan("cuda", "medium", None)), ("cuda", "medium"))
        self.assertEqual(next(hardware.plan("auto", "large-v3", 5800)), ("cuda", "small"))

    @patch("hardware.subprocess.run")
    def test_probe(self, run):
        run.return_value.stdout = "6280\n"
        self.assertEqual(hardware.free_vram(), 6280)
        run.return_value.stdout = "N/A"
        self.assertIsNone(hardware.free_vram())
        run.side_effect = FileNotFoundError()
        self.assertIsNone(hardware.free_vram())

    @patch("hardware.free_vram", return_value=4400)
    def test_init_and_lazy_failure_then_cpu(self, probe):
        def failed():
            raise RuntimeError("GPU out of memory")
            yield
        gpu, cpu = Mock(), Mock()
        gpu.transcribe.return_value = failed(), SimpleNamespace(language="ja")
        cpu.transcribe.return_value = [SimpleNamespace(text="  日本語  ")], SimpleNamespace(language="ja")
        factory = Mock(side_effect=[RuntimeError("GPU error"), gpu, cpu])
        with patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=factory)}):
            engine = hardware.Whisper({}, Mock())
            self.assertEqual(engine.recognize([0.2], "ja"), ("日本語", "ja"))
            self.assertEqual(engine.device, "cpu")
            self.assertEqual([c.args[0] for c in factory.call_args_list], ["base", "tiny", "base"])
            self.assertEqual(cpu.transcribe.call_args.kwargs["language"], "ja")
            self.assertEqual(factory.call_args.kwargs["compute_type"], "int8")


if __name__ == "__main__":
    unittest.main()

class ClipTests(unittest.TestCase):
    def test_encoder_reuses_only_identical_features(self):
        import numpy as np
        class Encoder:
            def encode(self, features):
                return object()
        class Model(hardware.ClipEncoder, Encoder):
            pass
        m = Model()
        a = np.ones((80, 10))
        first = m.encode(a)
        self.assertIs(first, m.encode(a.copy()))
        a[1, 0] = 0
        self.assertIsNot(first, m.encode(a))

    def test_no_speech_skips_inference(self):
        import numpy as np
        engine = object.__new__(hardware.Whisper)
        engine.local = True
        engine.model = Mock()
        self.assertEqual(engine.recognize(np.zeros(16000)), ("", ""))
        engine.model.transcribe.assert_not_called()

    def test_transcript_quality_separate_from_language(self):
        engine = object.__new__(hardware.Whisper)
        engine.local = True
        engine.model = Mock()
        engine.model.transcribe.return_value = ([SimpleNamespace(text="말", avg_logprob=-0.9)],
                                                SimpleNamespace(language="ko", language_probability=.99))
        self.assertEqual(engine._infer([], None), ("말", "ko"))
        self.assertTrue(engine.confident)
        self.assertTrue(engine.low_quality)
