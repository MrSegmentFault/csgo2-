"""Offline regression tests. No game, keys, network, or GPU required."""
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core


class AudioTests(unittest.TestCase):
    def test_segment_silence_and_reset(self):
        seg = core.Segmenter(rate=100, silence_seconds=.5)
        self.assertIsNone(seg.push(np.zeros(100)))
        self.assertIsNone(seg.push(np.ones(50)))
        self.assertIsNone(seg.push(np.zeros(25)))
        audio = seg.push(np.zeros(25))
        np.testing.assert_array_equal(audio, np.r_[np.ones(50), np.zeros(50)])
        self.assertIsNone(seg.flush())

    def test_segment_max_and_short(self):
        seg = core.Segmenter(rate=100, max_seconds=1)
        seg.push(np.ones(5))
        self.assertIsNone(seg.flush())
        self.assertEqual(len(seg.push(np.ones(100))), 100)

    def test_resample_48k(self):
        audio = core.resample(np.ones(4800), 48000, 16000)
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(len(audio), 1600)
        np.testing.assert_allclose(audio, 1)

    def test_read_stereo_wav(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "voice.wav"
            with wave.open(str(path), "wb") as out:
                out.setparams((2, 2, 24000, 0, "NONE", ""))
                out.writeframes(np.array([16384, 16384, 100, -100], dtype="<i2").tobytes())
            audio, rate = core.read_wav(path)
            self.assertEqual(rate, 24000)
            np.testing.assert_allclose(audio, [.5, 0])


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.client = core.Translator(dict(api_base="https://example.invalid/v1/",
                                           api_model="test", api_key="fake-test-key"))

    def test_simplified_chinese(self):
        self.assertEqual(core.simplified("B點有兩個敵人，快轉點！", "zh"), "B点有两个敌人，快转点！")

    def test_preserve_japanese(self):
        self.assertEqual(core.simplified("敵が二人", "ja"), "敵が二人")

    def test_ocr_dedup(self):
        chat = core.ChatDeduper()
        self.assertEqual(chat.new_lines("Go   A\nGo A\nB 쪽으로"), ["Go A", "B 쪽으로"])
        self.assertEqual(chat.new_lines("GO A\nB 쪽으로\nミッド"), ["ミッド"])
        self.assertEqual(chat.new_lines(""), [])
        self.assertEqual(chat.new_lines("Go A"), ["Go A"])

    @patch("core.urllib.request.urlopen")
    def test_language_requests(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": " translated "}}]}).encode()
        for code in ("zh", "en", "ru", "fr", "ja", "ko"):
            with self.subTest(language=code):
                self.assertEqual(self.client.translate("守住 A", code), "translated")
                req = urlopen.call_args.args[0]
                self.assertEqual(req.full_url, "https://example.invalid/v1/chat/completions")
                body = json.loads(req.data)
                self.assertIn(core.LANGS[code], body["messages"][0]["content"])
                self.assertEqual(body["messages"][1]["content"], "守住 A")
                self.assertTrue(core.LOCALES[code].startswith(code + "-"))

    @patch("core.urllib.request.urlopen")
    def test_http_error(self, urlopen):
        urlopen.side_effect = HTTPError("url", 401, "unauthorized", {}, None)
        with self.assertRaisesRegex(RuntimeError, "401") as error:
            self.client.translate("hi", "fr")
        self.assertNotIn("fake-test-key", str(error.exception))

    def test_empty_translation(self):
        with patch.object(self.client, "request", return_value=b'{"choices":[{"message":{"content":" "}}]}'):
            with self.assertRaises(RuntimeError):
                self.client.translate("hi", "ru")


if __name__ == "__main__":
    unittest.main()


class OfflineGreetingTests(unittest.TestCase):
    def test_direct_greetings(self):
        from offline import LocalTranslator
        tr = LocalTranslator(None)
        for code, phrase, expected in [
            ("ja", "おはようございます。", "早上好"), ("ja", "おはよう ございます！", "早上好"),
            ("ja", "こんにちは。", "你好"), ("fr", "Bonjour.", "你好"),
            ("ru", "Доброе утро!", "早上好"), ("en", "Good morning.", "早上好"),
            ("ja", "おはようございます。ありがとう。", "早上好。谢谢")]:
            self.assertEqual(tr.translate(phrase, code, "zh"), expected)

    def test_no_partial_match(self):
        from offline import greeting
        self.assertIsNone(greeting("おはようございますと言った", "ja"))
        self.assertIsNone(greeting("Bonjour tout le monde.", "fr"))


class AudioCacheTests(unittest.TestCase):
    def test_latest_team_and_mic_priority(self):
        cache = core.AudioCache()
        cache.put("stale")
        cache.put("team")
        cache.put("mine", 2, "fr")
        self.assertEqual(cache.take(), (2, "fr", "mine"))
        self.assertEqual(cache.take(), (None, None, "team"))

    def test_releases_samples(self):
        import weakref
        cache = core.AudioCache()
        clip = np.ones(16000)
        ref = weakref.ref(clip)
        cache.put(clip)
        del clip
        self.assertIsNotNone(ref())
        cache.take()
        self.assertIsNone(ref())
        cache.put("team")
        cache.put("voice", 1, "ja")
        cache.close()
        cache.put("late")
        self.assertIsNone(cache.mic)
        self.assertFalse(cache.team)
        self.assertEqual(cache.take(), (None, None, None))


class ModelProgressTests(unittest.TestCase):
    def test_download_progress_and_cache(self):
        import io
        import offline
        events = []
        body = b"x" * 300000
        response = io.BytesIO(body)
        response.headers = {"Content-Length": str(len(body))}
        with tempfile.TemporaryDirectory() as tmp, patch("offline.urllib.request.urlopen", return_value=response) as net:
            dest = Path(tmp) / "model.bin"
            for _ in range(2):
                offline.fetch("https://example.invalid/model", dest, lambda k, d: events.append(d))
            self.assertEqual(net.call_count, 1)
            self.assertEqual(events[-2][1:], (len(body), len(body)))
            self.assertIsNone(events[-1])
            self.assertEqual(dest.read_bytes(), body)

    def test_interrupted_download(self):
        import io
        import offline
        response = io.BytesIO(b"half")
        response.headers = {"Content-Length": "20"}
        events = []
        with tempfile.TemporaryDirectory() as tmp, patch("offline.urllib.request.urlopen", return_value=response):
            dest = Path(tmp) / "model.bin"
            with self.assertRaises(IOError):
                offline.fetch("https://example.invalid/model", dest, lambda k,d: events.append(d))
            self.assertFalse(dest.exists())
            self.assertIsNone(events[-1])


class BurstTests(unittest.TestCase):
    def test_fast_pause(self):
        s = core.Segmenter(max_seconds=3.8, silence_seconds=.30, rate=100)
        s.push(np.ones(80))
        self.assertIsNone(s.push(np.zeros(20)))
        self.assertEqual(len(s.push(np.zeros(10))), 110)

    def test_two_back_to_back(self):
        c = core.AudioCache(2)
        c.put("one")
        c.put("two")
        c.put("own", 7, "ru")
        self.assertEqual(c.take()[2], "own")
        self.assertEqual(c.take()[2], "one")
        self.assertEqual(c.take()[2], "two")


class CalloutTests(unittest.TestCase):
    def test_multilingual_counts(self):
        from callouts import callout
        for code, line in [('en','Two enemies at B!'),('ru','Двое на Б.'),('fr','Deux en B.'),
                           ('ko','B에 두 명'),('ja','Ｂに二人いる。')]:
            self.assertEqual(callout(line,code,'zh'), 'B点两人')

    def test_number_place_round_trip(self):
        from callouts import callout
        for code in ('ja','ru','fr','ko','en'):
            for site in ('A点','B点','中路','长道','短道'):
                for count in '一两三四五':
                    text = site + count + '人'
                    self.assertEqual(callout(callout(text, 'zh', code),code,'zh'), text)

    def test_preserve_context_and_negation(self):
        from callouts import callout
        self.assertIsNone(callout('Should we rotate to B?', 'en','zh'))
        self.assertIsNone(callout('Two enemies at B?', 'en','zh'))
        self.assertIsNone(callout('I thought he was defusing', 'en','zh'))
        self.assertEqual(callout("Don't rotate to B!",'en','zh'),'别转B点')

    def test_compound(self):
        from offline import LocalTranslator
        t = LocalTranslator(None)
        self.assertEqual(t.translate('Two mid. One short.', 'en','zh'), '中路两人，短道一人')
        self.assertEqual(t.translate('我来拆包', 'zh','ja'), '私が解除する')


class QuestionTests(unittest.TestCase):
    def test_origin_question(self):
        from offline import LocalTranslator
        tr = LocalTranslator(None)
        for text in ("あなたはどこから来ましたか？", "あなたはどこから来 ましたか", "どこから来ましたか。", "どこから来たの？"):
            self.assertEqual(tr.translate(text, "ja", "zh"), "你从哪里来？")
        self.assertEqual(tr.translate("你从哪里来", "zh", "ja"), "どこから来ましたか？")

    def test_other_meanings(self):
        from callouts import callout
        for text, expected in (("どこで手に入れたの？","你从哪里弄到的？"),
                               ("どこに行きますか？","你要去哪里？"),
                               ("どこに住んでいますか？","你住在哪里？"),
                               ("出身はどこですか？","你是哪里人？")):
            self.assertEqual(callout(text,"ja","zh"),expected)
        self.assertIsNone(callout("彼はどこから来ましたか？","ja","zh"))
        self.assertIsNone(callout("Two mid?", "en","zh"))


class DirectModelTests(unittest.TestCase):
    def test_no_english_pivot(self):
        from offline import LocalTranslator
        tr = LocalTranslator(None)
        with patch.object(tr, "direct_translate", return_value="result") as translate, patch.object(tr,"load") as load:
            for code in ("ru", "fr", "ja", "ko"):
                for source, target in ((code, "zh"), ("zh", code)):
                    self.assertEqual(tr.translate("123 sample", source, target), "result")
                    translate.assert_called_with("123 sample",source,target)
            self.assertEqual(translate.call_count, 8)
            load.assert_not_called()

    def test_direct_model_tags(self):
        from offline import LocalTranslator
        from unittest.mock import Mock
        from types import SimpleNamespace
        tr = LocalTranslator(None)
        sp, model = Mock(), Mock()
        tr.multilingual = sp, model
        sp.encode.return_value = ["東京"]
        sp.decode.return_value = "东京"
        model.translate_batch.return_value = [SimpleNamespace(hypotheses=[["__zh__", "东京"]])]
        self.assertEqual(tr.translate("東京", "ja","zh"), "东京")
        self.assertEqual(model.translate_batch.call_args.args[0], [["__ja__", "東京", "</s>"]])
        self.assertEqual(model.translate_batch.call_args.kwargs["target_prefix"], [["__zh__"]])
        sp.decode.assert_called_once_with(["东京"])
