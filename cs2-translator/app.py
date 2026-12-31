"""Cross-platform desktop controller for CS2 Translator."""
import ctypes
import os
import queue
import shutil
import sys
import tkinter as tk
from tkinter import ttk, messagebox, font
from urllib.parse import urlsplit

from core import Session, device_catalog

LANG = {"自动识别": "", "英语": "en", "俄语": "ru", "韩语": "ko", "日语": "ja", "法语": "fr", "中文": "zh"}
WINDOWS = os.name == "nt"
SYSTEM_TTS = "Windows" if WINDOWS else ("macOS" if sys.platform == "darwin" else "Linux")


def tesseract_path():
    found = shutil.which("tesseract")
    if found:
        return found
    if WINDOWS:
        return os.path.join(os.getenv("ProgramFiles", r"C:\Program Files"), "Tesseract-OCR", "tesseract.exe")
    return next((p for p in ("/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract",
                             "/usr/bin/tesseract") if os.access(p, os.X_OK)), "tesseract")


class App:
    def __init__(self, root):
        self.root = root
        root.title("CS2  ·  战术翻译助手")
        root.minsize(630, 530)
        families = set(font.families(root))
        face = next((s for s in ("Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC",
                                 "WenQuanYi Micro Hei") if s in families),
                    font.nametofont("TkDefaultFont").actual("family"))
        root.option_add("*Font", (face, 10))
        self.events = queue.Queue()
        self.session = None
        self.values, self.fields, self.devices = {}, {}, {}
        self.hide = None
        self.status = tk.StringVar(value="待机")
        self.generation = 0
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        header = tk.Frame(frame, bg="#112236")
        header.pack(fill="x", pady=(0, 12))
        tk.Label(header, text="CS2   /   实时翻译", fg="#60edd0", bg="#112236",
                 font=(face, 15, "bold")).pack(side="left", padx=12, pady=9)
        tk.Label(header, text="F8  按住录音     F9  按住发送", bg="#112236",
                 fg="white").pack(side="right", padx=12)
        switches = ttk.Frame(frame)
        switches.pack(fill="x", pady=(0, 10))
        self.checks = []
        for key, label in (("listen", "队友语音 → 中文"), ("speak", "译音 → 队友"), ("ocr", "聊天 OCR")):
            self.values[key] = tk.BooleanVar(value=key == "listen")
            box = ttk.Checkbutton(switches, text=label, variable=self.values[key])
            box.pack(side="left", padx=8)
            self.checks.append(box)
        book = ttk.Notebook(frame)
        book.pack(fill="x")
        audio, service, scan = [ttk.Frame(book, padding=10) for _ in range(3)]
        for tab, title in zip((audio, service, scan), ("  语音与设备  ", "  翻译服务  ", "  聊天识别  ")):
            book.add(tab, text=title)
            tab.columnconfigure(1, weight=1)
        self.field(audio, "source_lang", "队友语言", "自动识别", list(LANG))
        self.field(audio, "target_lang", "回复语言", "自动识别", list(LANG)[:-1])
        for key, text in (("speaker", "游戏播放设备" if WINDOWS else "游戏回送输入"), ("mic", "录音麦克风"), ("output", "译音输出设备")):
            self.field(audio, key, text, "", [])
        self.refresh_btn = ttk.Button(audio, text="刷新设备", command=self.refresh)
        self.refresh_btn.grid(row=5, column=0, pady=5)
        hint = ("译音选 CABLE Input，CS2 麦克风选 CABLE Output，语音键设为 F9。" if WINDOWS else
                "将游戏音频路由至回送输入。译音输出接虚拟麦克风，在游戏中单独开启语音。")
        ttk.Label(audio, text=hint,
                  wraplength=450).grid(row=5, column=1, sticky="w")
        self.field(service, "api_base", "API 地址", "https://api.openai.com/v1")
        self.field(service, "api_key", "API 密钥", "", secret=True)
        self.field(service, "api_model", "翻译模型", "gpt-4o-mini")
        self.field(service, "device", "识别设备", "auto", ["auto", "cpu", "cuda"])
        self.field(service, "whisper_model", "Whisper 模型", "auto", ["auto", "tiny", "base", "small", "medium", "large-v3"])
        self.field(service, "threshold", "声音阈值", "0.012")
        self.field(service, "tts_mode", "语音合成", SYSTEM_TTS, [SYSTEM_TTS, "API"])
        self.field(service, "tts_model", "API 语音模型", "tts-1")
        self.field(service, "tts_voice", "API 音色", "alloy")
        self.field(scan, "region", "左,上,宽,高", f"20,{max(0,root.winfo_screenheight()-350)},520,180")
        self.field(scan, "tesseract", "Tesseract 路径", tesseract_path())
        self.field(scan, "ocr_lang", "识别语言包", "eng")
        ttk.Label(scan, text="按屏幕像素设置聊天区域，避开悬浮字幕。多语言用 + 连接。\n"
                             "英语 eng，俄语 rus，韩语 kor，日语 jpn，法语 fra，简体中文 chi_sim。\n"
                             "请先安装所选 Tesseract 语言包。").grid(columnspan=2, sticky="w", pady=12)
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=9)
        self.start_btn = ttk.Button(bar, text="开始翻译", command=self.toggle)
        self.start_btn.pack(side="left")
        ttk.Button(bar, text="预览字幕", command=lambda: self.caption("预览  ·  Two at B!", "B 点有两人！")).pack(side="left", padx=8)
        self.hold_buttons = {}
        for code, label in ((0x77, "按住录音"), (0x78, "按住发送")):
            button = ttk.Button(bar, text=label, state="disabled")
            button.pack(side="left", padx=4)
            self.hold_buttons[code] = button
            button.bind("<ButtonPress-1>", lambda event, c=code: self.hold(c, True))
            for event in ("<ButtonRelease-1>", "<Leave>", "<Unmap>", "<FocusOut>"):
                button.bind(event, lambda e, c=code: self.hold(c, False))
        root.bind("<FocusOut>", lambda e: self.release() if e.widget is root else None, add="+")
        ttk.Label(frame, text="识别文本会发给所选 API，密钥仅在本次运行中使用。").pack(anchor="w")
        self.log = tk.Text(frame, height=5, bg="#112236", fg="#d9f4f2", relief="flat",
                           padx=10, pady=7, width=64, wrap="word", state="disabled")
        self.log.pack(fill="both", expand=True)
        ttk.Label(frame, textvariable=self.status, wraplength=600).pack(anchor="w", pady=(6, 0))
        self.overlay = tk.Toplevel(root)
        self.overlay.withdraw()
        self.overlay.overrideredirect(True)
        for key, value in (("-topmost", True), ("-alpha", .89)):
            try:
                self.overlay.attributes(key, value)
            except tk.TclError:
                pass
        self.overlay.configure(bg="#071525")
        self.original = tk.Label(self.overlay, fg="#d3dee7", bg="#071525", wraplength=710, pady=5)
        self.translated = tk.Label(self.overlay, fg="#69f1c7", bg="#071525", wraplength=710,
                                   font=(face, 17, "bold"), pady=6)
        self.original.pack(fill="x")
        self.translated.pack(fill="x")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.process)
        root.after(200, self.refresh)

    def field(self, tab, key, label, default, choices=None, secret=False):
        row = tab.grid_size()[1]
        ttk.Label(tab, text=label, width=15).grid(row=row, column=0, sticky="w")
        var = self.values[key] = tk.StringVar(value=default)
        w = (ttk.Combobox(tab, textvariable=var, values=choices, state="readonly")
             if choices is not None else ttk.Entry(tab, textvariable=var, show="*" if secret else ""))
        w.grid(row=row, column=1, sticky="ew", pady=2)
        self.fields[key] = w

    def refresh(self):
        if self.session:
            return
        try:
            devices = device_catalog()
        except Exception as exc:
            self.status.set(f"读取音频设备失败，可单独使用 OCR。{exc}")
            return
        for key, rows in zip(("speaker", "mic", "output"), devices):
            self.devices[key] = rows
            names = [name for _, name in rows]
            self.fields[key].configure(values=names)
            if key == "speaker" and not WINDOWS and self.values[key].get() not in names:
                self.values[key].set("")
                continue
            if self.values[key].get() not in names:
                self.values[key].set(next((n for n in names if "cable input" in n.lower()), "")
                                     if key == "output" else next(iter(names), ""))
        self.status.set("设备已刷新，请在翻译服务页设置 API。")

    def config(self):
        cfg = {k: v.get() for k, v in self.values.items()}
        if not any(cfg[k] for k in ("listen", "speak", "ocr")):
            raise ValueError("请至少选择一项翻译功能。")
        url = urlsplit(cfg["api_base"])
        local = url.hostname in ("localhost", "127.0.0.1", "::1")
        if not url.hostname or not (url.scheme == "https" or (url.scheme == "http" and local)):
            raise ValueError("API 地址需要 HTTPS 或本机 HTTP。")
        if url.hostname == "api.openai.com" and not cfg["api_key"].strip():
            raise ValueError("请在翻译服务页填写 API 密钥。")
        for key in ("source_lang", "target_lang"):
            cfg[key] = LANG[cfg[key]]
        for key in ("speaker", "mic", "output"):
            if cfg["listen" if key == "speaker" else "speak"]:
                idx = self.fields[key].current()
                if idx < 0:
                    raise ValueError("请选择所需的音频设备。")
                cfg[key] = self.devices[key][idx][0]
        if cfg["listen"] and not 0 < float(cfg["threshold"]) < 1:
            raise ValueError("声音阈值应介于 0 和 1 之间。")
        if cfg["ocr"]:
            region = [int(x) for x in cfg["region"].replace("，", ",").split(",")]
            if len(region) != 4 or not all(0 < x <= 8192 for x in region[2:]):
                raise ValueError("请填写左,上,宽,高四个整数，宽高为 1 至 8192。")
            cfg["region"] = region
            if not shutil.which(cfg["tesseract"]):
                raise ValueError("找不到 Tesseract，请检查程序路径。")
        return cfg

    def hold(self, code, down):
        if self.session and self.values["speak"].get():
            self.session.keys.hold(code, down)

    def release(self):
        for code in self.hold_buttons:
            self.hold(code, False)

    def toggle(self):
        if self.session:
            self.release()
            self.session.stop()
            self.session = None
            self.generation += 1
            self.overlay.withdraw()
            self.status.set("已停止")
        else:
            try:
                cfg = self.config()
            except ValueError as exc:
                messagebox.showwarning("请检查配置", str(exc))
                return
            generation = self.generation
            self.session = Session(cfg, lambda kind, data: self.events.put((generation, kind, data)))
            self.status.set("正在启动…")
            self.session.start()
        self.start_btn.configure(text="停止翻译" if self.session else "开始翻译")
        for button in self.hold_buttons.values():
            button.state(["!disabled" if self.session and self.values["speak"].get() else "disabled"])
        for w in [*self.fields.values(), *self.checks, self.refresh_btn]:
            w.state(["disabled" if self.session else "!disabled"])

    def process(self):
        for _ in range(50):
            try:
                generation, kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if generation != self.generation:
                continue
            if kind in ("incoming", "outgoing", "chat"):
                channel = {"incoming": "队友", "outgoing": "我", "chat": "聊天"}[kind]
                lang, raw, line = data
                text = f"{channel} · {lang}    {raw}"
                self.caption(text, line)
                text += "\n" + line
            else:
                self.status.set(str(data))
                if kind != "error":
                    if str(data).startswith(("译音就绪", "正在向", "译音发送", "播放已中断", "F8 ")):
                        self.caption("语音发送", str(data))
                    continue
                text = str(data)
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.delete("1.0", "end-151lines")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.root.after(80, self.process)

    def caption(self, raw, text):
        if self.hide:
            self.root.after_cancel(self.hide)
        self.original.configure(text=raw[:140])
        self.translated.configure(text=text[:160])
        top = self.overlay
        top.update_idletasks()
        width = min(750, self.root.winfo_screenwidth())
        x = max(0, (self.root.winfo_screenwidth() - width) // 2)
        y = max(0, int(self.root.winfo_screenheight() * .84) - top.winfo_reqheight())
        top.geometry(f"{width}x{top.winfo_reqheight()}+{x}+{y}")
        top.deiconify()
        if os.name == "nt":
            api = ctypes.windll.user32
            hwnd = api.GetParent(top.winfo_id()) or top.winfo_id()
            api.SetWindowLongW(hwnd, -20, api.GetWindowLongW(hwnd, -20) | 0x08080020)
        self.hide = self.root.after(5500, top.withdraw)

    def close(self):
        if self.session:
            self.release()
            self.session.stop()
        self.root.destroy()


def main():
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()
        if "--settings" not in sys.argv:
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.CreateMutexW.restype = ctypes.c_void_p
            # The OS releases the handle when this process exits.
            handle = kernel.CreateMutexW(None, False, r"Local\CS2Translator.Quick")
            if handle and ctypes.get_last_error() == 183:
                return
            kernel.GetCurrentProcess.restype = ctypes.c_void_p
            kernel.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
            kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL
    root = tk.Tk()
    if WINDOWS and "--settings" not in sys.argv:
        from quick import Quick
        Quick(root)
    else:
        App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
