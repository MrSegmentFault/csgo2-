"""Local speech and translation assets, shared across app upgrades."""
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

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


class LocalTranslator:
    def __init__(self, emit):
        self.emit = emit
        self.models = {}

    def load(self, source, target):
        import ctranslate2
        import sentencepiece
        pair = f"{source}_{target}"
        if pair in self.models:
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
        self.models[pair] = sp, model
        return sp, model

    def translate(self, text, source, target):
        if source == target:
            return text
        if "en" not in (source, target):
            text = self.translate(text, source, "en")
            source = "en"
        sp, model = self.load(source, target)
        result = model.translate_batch([sp.encode(text, out_type=str)], beam_size=2, max_decoding_length=100)
        return "".join(result[0].hypotheses[0]).replace("▁", " ").strip()
