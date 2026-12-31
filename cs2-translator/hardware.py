"""Adaptive multilingual faster-whisper inference for a single ASR worker."""
import gc
import subprocess

RESERVE_MIB = 3072
# Conservative planning budgets, not measured memory guarantees.
BUDGETS = {"large-v3": 6000, "medium": 3500, "small": 2000, "base": 1200, "tiny": 1024}


def free_vram():
    """Read GPU 0, matching the default CTranslate2 device_index."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--id=0", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return max(0, int(result.stdout.strip()))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def plan(device, model, free):
    if device not in ("auto", "cuda", "cpu"):
        raise ValueError("未知的推理设备")
    available = max(0, (free or 0) - RESERVE_MIB)
    fits = [name for name, cost in BUDGETS.items() if cost <= available]
    if device == "cuda" or (device == "auto" and fits):
        if model == "auto":
            gpu = fits or ["tiny"]
        else:
            smaller = [name for name in fits if BUDGETS[name] < BUDGETS.get(model, 0)]
            gpu = [model] + smaller if device == "cuda" or model in fits else smaller
        for name in gpu:
            yield "cuda", name
    if device == "cpu" and model != "auto":
        yield "cpu", model
    else:
        yield "cpu", "tiny" if model == "tiny" else "base"
    if model != "tiny":
        yield "cpu", "tiny"


class Whisper:
    def __init__(self, cfg, emit):
        from faster_whisper import WhisperModel
        self.factory = WhisperModel
        self.local = cfg.get("local", False)
        self.emit = emit
        self.model = None
        device = cfg.get("device", "auto")
        free = None if device == "cpu" else free_vram()
        if free is not None:
            emit("status", f"GPU 0 可用 {free} MiB，自动模式为游戏预留 {RESERVE_MIB} MiB")
        self.options = plan(device, cfg.get("whisper_model", "auto"), free)
        self._load()

    def _load(self, reason=""):
        self.model = None
        gc.collect()
        for device, name in self.options:
            self.device, self.model_name = device, name
            self.emit("status", f"加载 {name} / {device}（首次可能下载模型）")
            try:
                path = name
                if self.local:
                    from offline import speech_path
                    path = speech_path(name, self.emit)
                self.model = self.factory(path, device=device,
                                          compute_type="float16" if device == "cuda" else "int8")
                return
            except (RuntimeError, OSError, ValueError) as exc:
                reason = str(exc)
                self.emit("status", f"{device} / {name} 加载失败，尝试备用方案：{reason}")
        raise RuntimeError(f"没有可用的识别模型：{reason}")

    def _infer(self, samples, language):
        segments, info = self.model.transcribe(
            samples, language=language, beam_size=1, vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt="Counter-Strike 2 communications. A site, B site, mid, CT, smoke, flash.")
        text = " ".join(s.text for s in segments)
        return " ".join(text.split()), info.language

    def recognize(self, samples, language=None):
        import numpy as np
        samples = np.ascontiguousarray(samples, dtype=np.float32)
        while self.model is not None:
            try:
                return self._infer(samples, language)
            except (RuntimeError, OSError) as exc:
                reason = str(exc)
                self.emit("status", f"{self.device} / {self.model_name} 识别失败，切换模型：{reason}")
            # Drop exception traceback and failed generator before releasing GPU weights.
            self._load(reason)
        raise RuntimeError("识别模型不可用，请重新启动翻译")
