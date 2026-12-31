"""Local speech and translation assets, shared across app upgrades."""
import os
import re
import unicodedata
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile
from collections import OrderedDict

CACHE = Path(os.getenv("LOCALAPPDATA", Path.home() / ".cache")) / "CS2Translator" / "models"


def fetch(url, path, emit):
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "CS2Translator/1.0"})
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        part = Path(tmp) / "download"
        with urllib.request.urlopen(request, timeout=45) as response, part.open("wb") as stream:
            size = int(response.headers.get("Content-Length", 0))
            while chunk := response.read(1024 * 1024):
                stream.write(chunk)
                if size:
                    emit("status", f"下载 {path.name}  {stream.tell()*100//size}%")
            if not stream.tell() or size and stream.tell() != size:
                raise IOError("下载不完整，请检查网络")
        part.replace(path)


def speech_path(name, emit):
    for file in ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin"):
        fetch(f"https://huggingface.co/Systran/faster-whisper-{name}/resolve/main/{file}",
              CACHE / name / file, emit)
    return str(CACHE / name)


# Translate complete short utterances before the English pivot loses distinctions.
GREETINGS = {
    "ja": {
        "おはようございます": "早上好", "おはよう": "早上好", "お早うございます": "早上好",
        "お早う": "早上好", "こんにちは": "你好", "こんばんは": "晚上好",
        "おやすみ": "晚安", "おやすみなさい": "晚安", "ありがとう": "谢谢",
        "ありがとうございます": "谢谢你", "ありがとうございました": "谢谢你",
        "すみません": "不好意思", "ごめんなさい": "对不起", "さようなら": "再见",
        "よろしくお願いします": "请多关照", "どういたしまして": "不客气",
    },
    "fr": {"bonjour": "你好", "salut": "你好", "bonsoir": "晚上好", "bonne nuit": "晚安",
           "merci": "谢谢", "merci beaucoup": "非常感谢", "au revoir": "再见"},
    "ru": {"доброе утро": "早上好", "добрый день": "你好", "добрый вечер": "晚上好",
           "привет": "你好", "здравствуйте": "你好", "спасибо": "谢谢", "до свидания": "再见"},
    "ko": {"안녕하세요": "你好", "좋은 아침입니다": "早上好", "감사합니다": "谢谢"},
    "en": {"good morning": "早上好", "hello": "你好", "hi": "你好", "good evening": "晚上好",
           "good afternoon": "下午好", "good night": "晚安", "thanks": "谢谢", "thank you": "谢谢你"},
}


def greeting(text, source):
    key = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
    key = key.rstrip("。.!~ ")
    if source == "ja":
        key = key.replace(" ", "")
    return GREETINGS.get(source, {}).get(key)


class LocalTranslator:
    def __init__(self, emit):
        self.emit = emit
        self.models = OrderedDict()

    def load(self, source, target):
        import ctranslate2
        import sentencepiece
        pair = f"{source}_{target}"
        if pair in self.models:
            self.models.move_to_end(pair)
            return self.models[pair]
        version = "1_1" if {source, target} & {"ja", "ko"} else "1_9"
        dest = CACHE / (pair + "_" + version)
        if not dest.exists():
            archive = CACHE / (pair + ".zip")
            fetch(f"https://argos-net.com/v1/translate-{pair}-{version}.argosmodel", archive, self.emit)
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp, zipfile.ZipFile(archive) as z:
                for entry in z.namelist():
                    _, _, rel = entry.partition("/")
                    if rel == "sentencepiece.model" or rel.startswith("model/"):
                        out = Path(tmp) / "data" / rel
                        if entry.endswith("/") or not out.resolve().is_relative_to(Path(tmp).resolve()):
                            continue
                        out.parent.mkdir(exist_ok=True, parents=True)
                        with z.open(entry) as src, out.open("wb") as f:
                            shutil.copyfileobj(src, f)
                if not dest.exists():
                    (Path(tmp) / "data").rename(dest)
        sp = sentencepiece.SentencePieceProcessor(model_proto=(dest / "sentencepiece.model").read_bytes())
        model = ctranslate2.Translator(str(dest / "model"), device="cpu", compute_type="int8", intra_threads=2)
        if len(self.models) >= 4:
            self.models.popitem(last=False)
        self.models[pair] = sp, model
        return sp, model

    def translate(self, text, source, target):
        if source == target:
            return text
        if target == "zh":
            direct = greeting(text, source)
            if direct:
                return direct
            parts = re.split(r"(?<=[。！？!])\s*|(?<=\.)\s+", text.strip(), maxsplit=1)
            if len(parts) == 2 and parts[1] and greeting(parts[0], source):
                return greeting(parts[0], source) + "。" + self.translate(parts[1], source, target)
        if "en" not in (source, target):
            text = self.translate(text, source, "en")
            source = "en"
        sp, model = self.load(source, target)
        result = model.translate_batch([sp.encode(text, out_type=str)], beam_size=2, max_decoding_length=100)
        return "".join(result[0].hypotheses[0]).replace("▁", " ").strip()
