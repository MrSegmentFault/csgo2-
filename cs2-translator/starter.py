import sys
from pathlib import Path
import tkinter as tk
import app

if "--test" in sys.argv:
    from unittest.mock import patch
    from quick import Quick
    import offline
    import faster_whisper, soundcard, sounddevice, sentencepiece
    root = tk.Tk()
    with patch.object(Quick, "detect", lambda self: None):
        ui = Quick(root)
        root.update()
        assert root.winfo_viewable()
        ui.close()
elif "--smoke" in sys.argv:
    from quick import Quick
    root = tk.Tk()
    ui = Quick(root)
    import time
    deadline = time.monotonic() + 45
    def check():
        if (ui.session and ui.session.ready.is_set()
                and (not ui.session.cfg["listen"] or ui.session.loopback_ready.is_set())
                and all(t.is_alive() for t in ui.session.threads)):
            ui.close()
        elif time.monotonic() > deadline or "失败" in ui.status.get() or "不可用" in ui.status.get():
            ui.close()
            sys.exit(1)
        else:
            root.after(150, check)
    root.after(150, check)
    root.mainloop()
else:
    app.main()
