"""Automatic Windows mode. Tk owns the clipboard and the only visible window."""
import ctypes
import queue
import sys
import time
import threading
import tkinter as tk

from core import Session, clean_text
from desktop import auto_mic, device_catalog, game_window, chat_input, paste_chat


NAMES = {"en": "英语", "ru": "俄语", "zh": "中文", "fr": "法语", "ko": "韩语", "ja": "日语"}


def defaults():
    import soundcard
    from offline import CACHE
    sources, inputs, _ = device_catalog()
    mic = auto_mic(inputs)
    speaker = soundcard.default_speaker() if sources else None
    if mic is None and not speaker:
        raise RuntimeError("未找到音频设备")
    return dict(local=True, listen=bool(speaker), speaker=speaker.id if speaker else None,
                mic=mic, text_chat=mic is not None, speak=False, ocr=False,
                threshold=.012, source_lang="", target_lang="", whisper_model="small" if (CACHE / "small" / "model.bin").is_file() else "base")


class Quick:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.session = None
        self.audio_error = None
        self.window = None
        self.pending = None
        self.preview_until = 0.0
        self.waiting_subtitle = None
        self.gate = ChatGate()
        root.title("CS2  ·  实时翻译")
        root.withdraw()
        root.overrideredirect(True)
        root.configure(bg="#091522")
        self.opacity = 78
        root.attributes("-alpha", self.opacity / 100)
        root.attributes("-topmost", True)
        self.width = min(740, root.winfo_screenwidth() - 32)
        root.geometry(f"{self.width}x42+{(root.winfo_screenwidth()-self.width)//2}+64")
        self.status = tk.StringVar(value="正在检测音频设备…")
        self.line = tk.StringVar(value="按住 F8 说话  ·  拖动字幕移位，滚轮调透明度")
        self.mode = tk.StringVar(value="自动识别")
        self.drag = None
        self.show_original = False
        self.original = ""
        self.scroll_timer = None
        bg = "#091522"
        self.badge = tk.Label(root, textvariable=self.mode, bg=bg, fg="#70f4d8",
                              font=("Microsoft YaHei UI", -14, "bold"), padx=12)
        self.badge.pack(side="left", fill="y")
        close = tk.Label(root, text="×", bg=bg, fg="#bacad5", font=("Segoe UI", -21), padx=10,
                         cursor="hand2")
        close.pack(side="right", fill="y")
        close.bind("<Button-1>", lambda event: self.close())
        self.strip = tk.Canvas(root, bg=bg, highlightthickness=0, height=42, width=1)
        self.strip.pack(side="left", fill="both", expand=True)
        self.caption = self.strip.create_text(0, 21, anchor="w", fill="white",
                            font=("Microsoft YaHei UI", -18, "bold"), text="")
        self.progress = None
        self.track = self.strip.create_rectangle(0, 38, 0, 42, fill="#385064", outline="", state="hidden")
        self.fill = self.strip.create_rectangle(0, 38, 0, 42, fill="#70f4d8", outline="", state="hidden")
        self.strip.bind("<Configure>", self.render)
        self.line.trace_add("write", self.render)
        self.status.trace_add("write", self.render)
        for widget in (self.strip, self.badge):
            widget.configure(cursor="fleur")
            widget.bind("<ButtonPress-1>", self.begin_drag)
            widget.bind("<B1-Motion>", self.move)
            widget.bind("<ButtonRelease-1>", lambda event: setattr(self, "drag", None))
        root.bind("<MouseWheel>", self.adjust_opacity)
        root.bind("<Button-3>", self.toggle_original)
        root.update_idletasks()
        if sys.platform == "win32":
            self.prevent_activation()
        root.deiconify()
        self.render()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(60, self.poll)
        root.after(15, self.watch)
        threading.Thread(target=self.detect, daemon=True).start()

    def prevent_activation(self):
        api = ctypes.windll.user32
        api.GetAncestor.restype = ctypes.c_void_p
        self.hwnd = ctypes.c_void_p(api.GetAncestor(ctypes.c_void_p(self.root.winfo_id()), 2))
        # WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW, preserving layered transparency.
        api.SetWindowLongW(self.hwnd, -20, api.GetWindowLongW(self.hwnd, -20) | 0x08000080)

    def begin_drag(self, event):
        self.drag = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def move(self, event):
        if self.drag is None:
            return
        x = max(0, min(self.root.winfo_screenwidth() - self.width, event.x_root - self.drag[0]))
        y = max(0, min(self.root.winfo_screenheight() - 42, event.y_root - self.drag[1]))
        if sys.platform == "win32":
            # Move only, never change z-order or activate the overlay.
            ctypes.windll.user32.SetWindowPos(self.hwnd, None, x, y, 0, 0, 0x0015)
        else:
            self.root.geometry(f"+{x}+{y}")

    def adjust_opacity(self, event):
        self.opacity = min(100, max(35, self.opacity + (5 if event.delta > 0 else -5)))
        self.root.attributes("-alpha", self.opacity / 100)

    def toggle_original(self, event=None):
        self.show_original = not self.show_original
        self.render()

    def render(self, *_):
        if self.scroll_timer:
            self.root.after_cancel(self.scroll_timer)
            self.scroll_timer = None
        status = self.status.get()
        important = status.startswith(("正在", "加载", "下载", "F8 ", "没有听清", "暂不支持",
                                       "仅收听", "队友语种", "无法", "已取消", "麦克风", "系统音频", "语音识别"))
        text = status if important or "失败" in status or "不可用" in status else self.line.get()
        if self.show_original and self.original and text == self.line.get() and self.original != text:
            text = f"{text}    ·    {self.original}"
        if self.progress:
            label, done, total = self.progress
            text = f"{label}   {done / 1048576:.1f} MB"
            if total:
                text = f"{label}   {done * 100 // total}%   {done / 1048576:.1f} / {total / 1048576:.1f} MB"
            width = self.strip.winfo_width()
            self.strip.coords(self.track, 0, 38, width, 42)
            if total:
                self.strip.coords(self.fill, 0, 38, width * min(done / total, 1), 42)
            else:
                x = int(time.monotonic() * 240) % (width + 90)
                self.strip.coords(self.fill, max(0, x-90), 38, min(width, x), 42)
        for bar in (self.track, self.fill):
            self.strip.itemconfigure(bar, state="normal" if self.progress else "hidden")
        self.strip.itemconfigure(self.caption, text=clean_text(text))
        self.strip.coords(self.caption, 0, 21)
        limit = self.strip.bbox(self.caption)[2] - self.strip.winfo_width()
        if limit > 0:
            def scroll(offset=0):
                self.strip.coords(self.caption, -offset, 21)
                self.scroll_timer = (self.root.after(24, scroll, min(limit, offset + 2))
                                     if offset < limit else None)
            self.scroll_timer = self.root.after(1100, scroll)

    def detect(self):
        try:
            from offline import install_bundled
            install_bundled(self.emit)
        except Exception as exc:
            self.emit("error", f"内置模型解压失败 · {exc}")
            return
        try:
            self.emit("devices", defaults())
        except Exception as exc:
            self.emit("error", f"音频设备不可用 · {exc}")

    def emit(self, kind, data):
        self.events.put((kind, data))

    def show_team(self, data):
        self.original = data[1]
        self.line.set(data[2][:150])
        self.status.set("我的译文已暂存 · 点聊天框粘贴" if self.pending else "队友 " + NAMES.get(data[0], data[0]) + " → 简体中文")

    def poll(self):
        redraw = False
        if getattr(self, "waiting_subtitle", None) and time.monotonic() >= self.preview_until:
            self.show_team(self.waiting_subtitle)
            self.waiting_subtitle = None
        for _ in range(500):
            try:
                kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                self.progress = data
                redraw = True
                continue
            if kind == "error" and str(data).startswith(("系统音频:", "麦克风/F8:")):
                self.audio_error = str(data)[:100]
            if kind == "devices":
                self.session = Session(data, self.emit)
                self.session.start()
            elif kind == "reset_draft":
                self.preview_until = 0.0
                self.waiting_subtitle = None
                self.window = game_window()
                self.pending = None
                self.gate = ChatGate()
            elif kind == "preview":
                turn, lang, raw, translated = data
                if turn == self.session.turn:
                    self.pending = self.window = None
                    self.preview_until = time.monotonic() + 1.5
                    self.status.set("我说的" + NAMES[lang] + " → 简体中文")
                    self.original = raw
                    self.line.set(translated[:150])
            elif kind == "draft":
                turn, target, raw, text = data
                if self.session.turn == turn:
                    text = clean_text(text)
                    self.preview_until = time.monotonic() + 1.5
                    self.draft_language = NAMES[target]
                    self.draft_original = self.original = raw
                    self.line.set(text[:120])
                    if self.window and self.window == game_window() and text:
                        self.pending = (turn, text, time.monotonic() + 45)
                        self.status.set("我的" + NAMES[target] + "译文 · U/Y 打开聊天后点输入框")
                    else:
                        self.status.set("仅预览 · 请在 CS2 前台按 F8")
            elif kind == "incoming":
                if time.monotonic() < getattr(self, "preview_until", 0):
                    self.waiting_subtitle = data
                    continue
                self.show_team(data)
            elif kind == "status" and data.startswith("队友语种") and time.monotonic() < self.preview_until:
                continue
            elif kind == "status" and data == "语音模型就绪":
                self.status.set("● 运行中  ·  本地翻译" if self.session.record else "仅收听 · 未找到实体麦克风")
            else:
                self.status.set(str(data)[:100])

        if redraw or (getattr(self, "progress", None) and not self.progress[2]):
            self.render()
        if self.session and hasattr(self, "mode"):
            target = self.session.reply_target()
            value = "回复" + NAMES[target]
            if self.pending:
                value = self.draft_language + " · 待粘贴"
            elif self.status.get().startswith("仅预览"):
                value = self.draft_language + " · 预览"
            elif self.status.get().startswith("我的译文 ·"):
                value = "回车发送"
            elif self.status.get().startswith("我说的"):
                value = self.status.get().split(" →")[0][3:] + " → 中"
            if self.mode.get() != value:
                self.mode.set(value)
        if getattr(self, "audio_error", None):
            self.status.set(self.audio_error)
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
                    self.original = getattr(self, "draft_original", "")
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
