"""Native audio capture, push-to-talk and local speech synthesis."""
import ctypes
from contextlib import contextmanager
import os
import subprocess
import sys
import threading


@contextmanager
def audio_thread():
    """COM initialization is per thread, including PortAudio WASAPI callers."""
    if sys.platform != "win32":
        yield
        return
    ole = ctypes.windll.ole32
    result = ole.CoInitializeEx(None, 0)
    if result not in (0, 1, -2147417850):  # RPC_E_CHANGED_MODE already has an apartment
        raise OSError(f"COM 0x{result & 0xffffffff:08x}")
    try:
        yield
    finally:
        if result in (0, 1):
            ole.CoUninitialize()


class Keys:
    def __init__(self):
        self.buttons = {k: threading.Event() for k in (0x77, 0x78)}
        self.physical = {k: threading.Event() for k in self.buttons}
        self.listener = None

    def hold(self, key, pressed):
        flag = self.buttons[key]
        flag.set() if pressed else flag.clear()

    def down(self, key):
        if self.buttons[key].is_set():
            return True
        if sys.platform == 'win32':
            return bool(ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000)
        return self.physical[key].is_set()

    def start(self, emit):
        if sys.platform == 'win32':
            return
        if os.environ.get('XDG_SESSION_TYPE') == 'wayland':
            emit('error', 'Wayland 下请使用窗口中的录音和播放按钮。')
            return
        try:
            from pynput import keyboard
            mapping = {keyboard.Key.f8: 0x77, keyboard.Key.f9: 0x78}
            def change(key, pressed):
                if key in mapping:
                    event = self.physical[mapping[key]]
                    event.set() if pressed else event.clear()
            self.listener = keyboard.Listener(on_press=lambda k: change(k, True),
                                              on_release=lambda k: change(k, False))
            self.listener.start()
        except Exception as exc:
            emit('error', f'全局快捷键不可用，请用窗口按钮。{exc}')

    def stop(self):
        if self.listener and self.listener.is_alive():
            self.listener.stop()
        for flag in (*self.buttons.values(), *self.physical.values()):
            flag.clear()


def device_catalog():
    import sounddevice as sd
    apis = sd.query_hostapis()
    inputs, outputs = [], []
    for i, d in enumerate(sd.query_devices()):
        api = apis[d['hostapi']]['name']
        if sys.platform == 'win32' and 'WASAPI' not in api:
            continue
        item = (i, f"{i}: {d['name']} ({api})")
        if d['max_input_channels']:
            inputs.append(item)
        if d['max_output_channels']:
            outputs.append(item)
    if sys.platform == 'win32':
        import soundcard as sc
        sources = [(str(s.id), s.name) for s in sc.all_speakers()]
    else:
        # Only explicitly routed computer audio should be translated.
        sources = list(inputs)
    return sources, inputs, outputs


def capture(source, stop):
    if sys.platform == 'win32':
        import soundcard as sc
        loop = sc.get_microphone(sc.get_speaker(source).id, include_loopback=True)
        with loop.recorder(samplerate=48000, channels=None, blocksize=4800) as stream:
            while not stop.is_set():
                yield stream.record(numframes=4800), 48000
    else:
        import sounddevice as sd
        info = sd.query_devices(source)
        rate = int(info['default_samplerate'])
        with sd.InputStream(device=source, samplerate=rate, dtype='float32',
                            channels=min(2, info['max_input_channels'])) as stream:
            while not stop.is_set():
                data, _ = stream.read(rate // 10)
                yield data, rate


def local_speech(text, target, path):
    if sys.platform == 'darwin':
        voices = subprocess.check_output(['say', '-v', '?'], text=True, timeout=8)
        names = []
        for line in voices.splitlines():
            fields = line.partition('#')[0].strip().rsplit(None, 1)
            if len(fields) == 2 and fields[1].split('_')[0] == target:
                names.append(fields[0])
        if not names:
            raise RuntimeError('请安装对应语言的 macOS 系统语音或选择 API 语音。')
        cmd = ['say', '-v', names[0], '-o', str(path), '--file-format=WAVE',
               '--data-format=LEI16@22050', '-f', '-']
    else:
        cmd = ['espeak-ng', '-v', target, '-w', str(path), '--stdin']
    subprocess.run(cmd, input=text.encode('utf-8'), timeout=30, check=True, capture_output=True)


def choose_mic(inputs, default):
    """Prefer an actual input over a virtual cable, even when cable is default."""
    virtual = ('cable output', 'vb-audio', 'blackhole', 'loopback', 'stereo mix',
               'monitor of', '.monitor', '立体声混音', 'voicemeeter', 'virtual audio')
    usable = [(i, name) for i, name in inputs if not any(v in name.lower() for v in virtual)]
    for i, _ in usable:
        if i == default:
            return i
    for i, name in usable:
        if any(x in name.lower() for x in ('mic', '麦克风', '话筒')):
            return i
    return usable[0][0] if usable else None


def auto_mic(inputs):
    import sounddevice as sd
    default = next((api.get('default_input_device', -1) for api in sd.query_hostapis()
                    if sys.platform == 'win32' and 'WASAPI' in api['name']), None)
    return choose_mic(inputs, sd.default.device[0] if default is None else default)


def game_window():
    if sys.platform != 'win32':
        return None
    api = ctypes.windll.user32
    api.GetForegroundWindow.restype = ctypes.c_void_p
    hwnd = api.GetForegroundWindow()
    title = ctypes.create_unicode_buffer(256)
    api.GetWindowTextW(ctypes.c_void_p(hwnd), title, len(title))
    if title.value.strip() != 'Counter-Strike 2':
        return None
    return hwnd


def chat_input(hwnd):
    """Poll only chat controls. CS2 draws its own widgets, so use client coordinates."""
    from ctypes import wintypes
    api = ctypes.windll.user32
    keys = {k for k in (85, 89, 1, 13, 27, 16, 17, 18, 91, 92)
            if api.GetAsyncKeyState(k) & 0x8000}
    rect, pt = wintypes.RECT(), wintypes.POINT()
    win = ctypes.c_void_p(hwnd)
    inside = (api.GetCursorPos(ctypes.byref(pt))
              and api.ScreenToClient(win, ctypes.byref(pt))
              and api.GetClientRect(win, ctypes.byref(rect))
              and 0 <= pt.x < rect.right * .55
              and rect.bottom * .50 <= pt.y < rect.bottom)
    return keys, bool(inside)


def paste_chat():
    """Only Ctrl+V. Never open chat or submit a message."""
    send = ctypes.windll.user32.keybd_event
    send(17, 0, 0, 0)
    try:
        send(86, 0, 0, 0)
        send(86, 0, 2, 0)
    finally:
        send(17, 0, 2, 0)
