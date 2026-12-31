"""Automatic Windows mode. Tk owns the clipboard and the only visible window."""
import queue
import time
import threading
import tkinter as tk

from core import Session, clean_text
from desktop import auto_mic, device_catalog, game_window, chat_input, paste_chat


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
        self.pending = None
        self.gate = ChatGate()
        root.title("CS2  ·  实时翻译")
        root.configure(bg="#102033")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        root.geometry(f"+{max(0, root.winfo_screenwidth()-410)}+55")
        self.status = tk.StringVar(value="正在检测音频设备…")
        self.line = tk.StringVar(value="F8 说话 · U/Y 打开聊天后点输入框")
        for var, color, size in ((self.status, "#64e9c8", 10), (self.line, "white", 12)):
            tk.Label(root, textvariable=var, bg="#102033", fg=color, width=38 if size == 10 else 32,
                     wraplength=340, font=("Microsoft YaHei UI", size), pady=7).pack()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(60, self.poll)
        root.after(15, self.watch)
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
                self.pending = None
                self.gate = ChatGate()
            elif kind == "draft":
                turn, lang, raw, text = data
                if self.session.turn == turn:
                    text = clean_text(text)
                    self.line.set(text[:120])
                    if self.window and self.window == game_window() and text:
                        self.pending = (turn, text, time.monotonic() + 45)
                        self.status.set("我的译文就绪 · U/Y 打开聊天后点输入框")
                    else:
                        self.status.set("仅预览 · 请在 CS2 前台按 F8")
            elif kind == "incoming":
                self.line.set(data[2][:120])
                self.status.set("我的译文已暂存 · 点聊天框粘贴" if self.pending else "● 运行中  ·  队友 " + data[0])
            elif kind == "status" and data == "语音模型就绪":
                self.status.set("● 运行中  ·  本地翻译" if self.session.record else "仅收听 · 未找到实体麦克风")
            else:
                self.status.set(str(data)[:100])

        self.root.after(60, self.poll)

    def watch(self):
        self.root.after(15 if self.window else 60, self.watch)
        if not self.window:
            return
        if game_window() != self.window or (self.pending and time.monotonic() > self.pending[2]):
            self.cancel()
            return
        keys, inside = chat_input(self.window)
        action = self.gate.update(keys, inside)
        if action == "cancel":
            self.cancel()
        elif action == "paste" and self.pending:
            turn, text, _ = self.pending
            self.pending = None
            hwnd, self.window = self.window, None
            if turn != self.session.turn or game_window() != hwnd:
                return
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
                if game_window() == hwnd and self.root.clipboard_get() == text:
                    paste_chat()
                    self.line.set(text[:120])
                    self.status.set("我的译文 · 回车发送 / Esc 取消")
            except (tk.TclError, OSError):
                self.status.set("无法粘贴 · 请重试")

    def cancel(self):
        if self.pending:
            self.status.set("已取消暂存 · F8 重新说话")
        self.pending = self.window = None

    def close(self):
        if self.session:
            self.session.stop()
        self.root.destroy()


class ChatGate:
    """Wait for chat-open key then one deliberate click, never an ordinary shot."""
    def __init__(self):
        self.previous = set()
        self.opened = self.pressed = False

    def update(self, keys, inside):
        down = keys - self.previous
        released = self.previous - keys
        self.previous = keys
        if keys & {13, 27}:
            self.opened = self.pressed = False
            return "cancel"
        if keys & {16, 17, 18, 91, 92}:
            self.pressed = False
            return
        if down & {85, 89}:
            self.opened = True
        if 1 in down:
            self.pressed = self.opened and inside
        if 1 in released:
            valid = self.pressed and self.opened and inside
            self.pressed = False
            if valid:
                return "paste"
