"""Automatic Windows mode. Tk owns the clipboard and the only visible window."""
import queue
import threading
import tkinter as tk

from core import Session, clean_text
from desktop import auto_mic, device_catalog, game_window, chat_keys


def defaults():
    import soundcard
    sources, inputs, _ = device_catalog()
    mic = auto_mic(inputs)
    speaker = soundcard.default_speaker() if sources else None
    if mic is None and not speaker:
        raise RuntimeError("未找到音频设备")
    return dict(local=True, listen=bool(speaker), speaker=speaker.id if speaker else None,
                mic=mic, text_chat=mic is not None, speak=False, ocr=False,
                threshold=.012, source_lang="", target_lang="", whisper_model="base")


class Quick:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.session = None
        self.window = None
        root.title("CS2  ·  实时翻译")
        root.configure(bg="#102033")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        root.geometry(f"+{max(0, root.winfo_screenwidth()-410)}+55")
        self.status = tk.StringVar(value="正在检测音频设备…")
        self.line = tk.StringVar(value="按住 F8 说话，松开后填入队伍聊天")
        for var, color, size in ((self.status, "#64e9c8", 10), (self.line, "white", 12)):
            tk.Label(root, textvariable=var, bg="#102033", fg=color, width=38 if size == 10 else 32,
                     wraplength=340, font=("Microsoft YaHei UI", size), pady=7).pack()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(60, self.poll)
        threading.Thread(target=self.detect, daemon=True).start()

    def detect(self):
        try:
            self.emit("devices", defaults())
        except Exception as exc:
            self.emit("error", f"音频设备不可用 · {exc}")

    def emit(self, kind, data):
        self.events.put((kind, data))

    def poll(self):
        for _ in range(50):
            try:
                kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "devices":
                self.session = Session(data, self.emit)
                self.session.start()
            elif kind == "reset_draft":
                self.window = game_window()
            elif kind == "draft":
                turn, lang, raw, text = data
                if self.session.turn == turn:
                    self.fill(turn, clean_text(text))
            elif kind == "incoming":
                self.line.set(data[2][:120])
                self.status.set("● 运行中  ·  队友 " + data[0])
            elif kind == "status" and data == "语音模型就绪":
                self.status.set("● 运行中  ·  本地翻译" if self.session.record else "仅收听 · 未找到实体麦克风")
            else:
                self.status.set(str(data)[:100])

        self.root.after(60, self.poll)

    def fill(self, turn, text):
        self.line.set(text[:120])
        hwnd = self.window
        if not text or not hwnd or game_window() != hwnd:
            self.status.set("仅预览 · 请在 CS2 前台按 F8")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            chat_keys()
        except (tk.TclError, OSError):
            self.status.set("无法填入 · 请重试")
            return

        def paste():
            try:
                if (self.session.turn == turn and game_window() == hwnd
                        and self.root.clipboard_get() == text):
                    chat_keys(paste=True)
                    self.status.set("请检查队伍聊天 · 回车发送 / Esc 取消")
                    return
            except (tk.TclError, OSError):
                pass
            self.status.set("已取消填入 · 窗口或剪贴板已更改")
        self.root.after(220, paste)

    def close(self):
        if self.session:
            self.session.stop()
        self.root.destroy()
